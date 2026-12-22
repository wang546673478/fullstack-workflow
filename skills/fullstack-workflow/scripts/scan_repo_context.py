#!/usr/bin/env python3
"""Zero-dependency repository context & OSS guardrail toolchain probe (<0.3s, stdlib-only).

Gives AI agents a low-token read-only snapshot without dumping source code or parsing ASTs:
1. Detects tech stacks, governance/SSOT docs (`AGENTS.md`, `docs/vision.md`, `docs/progress.md`),
   and `engineering-manifest.json` binding (so Codex/GPT gates stay intact).
2. Safely skips `.env*`/keys and symlink/junction reparse points (no Windows infinite loops).
3. Probes which best-in-class OSS guardrail CLIs are available locally (`lefthook`/`prek`,
   `gitleaks`, `biome`, `ruff`, `complexipy`, `cargo`, `jscpd`, `sg`/ast-grep, `knip`,
   `lizard`, `scc`, `tbls`, `atlas`) and detects existing repo guardrail config files.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import stat
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

PRUNE_DIRS = {
    ".git", ".hg", ".svn", "node_modules", ".next", ".nuxt", "dist", "build",
    "out", "target", ".venv", "venv", "env", "__pycache__", ".pytest_cache",
    ".turbo", ".cache", "coverage", "vendor", "third_party",
}
SECRET_NAMES = {".env", ".env.local", ".env.production", ".env.development", ".env.staging"}
SECRET_EXTS = {".pem", ".key", ".p12", ".pfx", ".keystore", ".jks"}
RULE_NAMES = {"agents.md", "claude.md", "gemini.md", "vision.md", "engineering-manifest.json"}
CONFIG_NAMES = {
    "package.json", "pyproject.toml", "requirements.txt", "cargo.toml", "go.mod",
    "docker-compose.yml", "docker-compose.yaml", "dockerfile", "makefile",
    "lefthook.yml", ".pre-commit-config.yaml", "biome.json", "biome.jsonc",
    "ruff.toml", "clippy.toml", ".jscpd.json", "sgconfig.yml", "knip.json", "atlas.hcl",
}
OSS_TOOLS = (
    ("lefthook", ("lefthook",), "Git hook runner (staged-files incremental)"),
    ("prek", ("prek",), "Rust pre-commit hook runner"),
    ("gitleaks", ("gitleaks",), "Staged secret/key diff scanner"),
    ("biome", ("biome",), "TS/JS cognitive complexity & max-lines linter"),
    ("ruff", ("ruff",), "Python complexity & dead-code linter"),
    ("complexipy", ("complexipy",), "Python Rust-based cognitive complexity"),
    ("clippy", ("cargo-clippy", "cargo"), "Rust cognitive complexity & dead_code"),
    ("jscpd", ("jscpd",), "150+ lang token clone & inner-block detector"),
    ("ast-grep", ("sg", "ast-grep"), "Cross-language AST guardrail rules"),
    ("knip", ("knip",), "TS/JS dead exports & orphan module cleaner"),
    ("lizard", ("lizard",), "Multi-language zero-config complexity fallback"),
    ("scc", ("scc", "tokei"), "Fast LOC & complexity counter"),
    ("tbls/atlas", ("tbls", "atlas"), "Read-only DB schema docs & diffing"),
)
REPO_GUARDRAIL_FILES = (
    "lefthook.yml", ".pre-commit-config.yaml", "biome.json", "biome.jsonc",
    "ruff.toml", "clippy.toml", ".jscpd.json", "sgconfig.yml", "knip.json",
    "eslint.config.js", "eslint.config.mjs", ".eslintrc.json", "atlas.hcl",
)


def is_reparse_or_link(p: Path) -> bool:
    try:
        st = os.lstat(p)
    except OSError:
        return True
    if stat.S_ISLNK(st.st_mode):
        return True
    attrs = getattr(st, "st_file_attributes", 0)
    return bool(attrs & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x0400))


def is_secret_file(name: str) -> bool:
    low = name.lower()
    if low in SECRET_NAMES or (low.startswith(".env.") and not low.endswith((".example", ".sample", ".template"))):
        return True
    return Path(low).suffix in SECRET_EXTS or low.startswith(("id_rsa", "id_ed25519"))


def classify_file(rel: str, fname: str, ext: str) -> str:
    low, rlow = fname.lower(), rel.lower()
    if low in RULE_NAMES or rlow.startswith(".cursor/rules/"):
        return "rule"
    if "migration" in rlow or low in {"schema.prisma", "schema.sql"} or ext == ".sql":
        return "migration"
    if ext in {".md", ".mdx"} or rlow.startswith("docs/"):
        return "doc"
    if low in CONFIG_NAMES:
        return "config"
    return "code" if ext in {".py", ".ts", ".tsx", ".js", ".jsx", ".rs", ".go", ".java", ".vue", ".svelte"} else "other"


def probe_oss_tools(root: Path) -> dict[str, Any]:
    installed, missing = [], []
    for label, bins, purpose in OSS_TOOLS:
        hit = next((b for b in bins if shutil.which(b)), None)
        (installed if hit else missing).append({"tool": label, "bin": hit, "purpose": purpose})
    repo_configs = [f for f in REPO_GUARDRAIL_FILES if (root / f).is_file()]
    return {"installed_on_path": installed, "missing_on_path": missing, "repo_guardrail_configs": repo_configs}


def _iter_repo_files(root: Path):
    for cur_dir, dirnames, filenames in os.walk(root, topdown=True, followlinks=False):
        cur_p = Path(cur_dir)
        dirnames[:] = [d for d in sorted(dirnames) if d not in PRUNE_DIRS and not is_reparse_or_link(cur_p / d)]
        for fname in sorted(filenames):
            fp = cur_p / fname
            if not is_reparse_or_link(fp):
                yield fp, fname, fp.relative_to(root).as_posix()


def scan_repository(root: Path, max_files: int = 5000) -> dict[str, Any]:
    root = root.resolve()
    role_counts: Counter[str] = Counter()
    ext_counts: Counter[str] = Counter()
    by_role: dict[str, list[str]] = defaultdict(list)
    skipped_secrets, has_ew_manifest, has_ew_marker = [], False, False
    total, truncated = 0, False

    for fp, fname, rel in _iter_repo_files(root):
        if total >= max_files:
            truncated = True
            break
        if fname == "engineering-manifest.json":
            has_ew_manifest = True
        if is_secret_file(fname):
            skipped_secrets.append(rel)
            continue
        total += 1
        ext = fp.suffix.lower()
        role = classify_file(rel, fname, ext)
        role_counts[role] += 1
        if ext:
            ext_counts[ext] += 1
        if len(by_role[role]) < 30:
            by_role[role].append(rel)
        if fname.lower() == "agents.md":
            try:
                if "<!-- engineering-workflow:start -->" in fp.read_text(encoding="utf-8", errors="ignore")[:8192]:
                    has_ew_marker = True
            except OSError:
                pass

    stacks = [
        name for name, matched in (
            ("Node/JS/TS", (root / "package.json").is_file() or bool(ext_counts[".ts"] + ext_counts[".tsx"] + ext_counts[".js"])),
            ("Python", (root / "pyproject.toml").is_file() or (root / "requirements.txt").is_file() or bool(ext_counts[".py"])),
            ("Rust", (root / "Cargo.toml").is_file() or bool(ext_counts[".rs"])),
            ("Go", (root / "go.mod").is_file() or bool(ext_counts[".go"])),
        ) if matched
    ]
    return {
        "root": str(root),
        "total_scanned_files": total,
        "truncated": truncated,
        "detected_stacks": stacks,
        "engineering_workflow_bound": has_ew_manifest or has_ew_marker,
        "role_counts": dict(role_counts),
        "top_extensions": dict(ext_counts.most_common(8)),
        "key_files": {k: by_role[k] for k in ("rule", "doc", "migration", "config") if by_role.get(k)},
        "excluded_secret_files_count": len(skipped_secrets),
        "oss_guardrails": probe_oss_tools(root),
    }


def format_markdown(rep: dict[str, Any]) -> str:
    og = rep["oss_guardrails"]
    installed_str = ", ".join(f"`{x['tool']}`" for x in og["installed_on_path"]) or "None"
    missing_str = ", ".join(f"`{x['tool']}`" for x in og["missing_on_path"]) or "None"
    cfg_str = ", ".join(f"`{c}`" for c in og["repo_guardrail_configs"]) or "None"
    lines = [
        f"# Repository Context & OSS Guardrail Probe: `{Path(rep['root']).name}`",
        "",
        f"- **Scanned**: `{rep['total_scanned_files']}`{' (truncated)' if rep['truncated'] else ''} | **Stacks**: {', '.join(rep['detected_stacks']) or 'None'} | **Excluded Secrets**: `{rep['excluded_secret_files_count']}`",
        f"- **`engineering-manifest.json` Bound**: `{'YES (Activate 7-Rule Bridge!)' if rep['engineering_workflow_bound'] else 'No'}`",
        f"- **Repo Guardrail Configs**: {cfg_str}",
        f"- **OSS Tools Ready on PATH**: {installed_str}",
        f"- **OSS Tools Missing on PATH**: {missing_str}",
        "",
    ]
    for key, title in (("rule", "Governance & Rule Files"), ("doc", "Docs & SSOT"), ("migration", "Migrations & Schema"), ("config", "Key Configs")):
        items = rep["key_files"].get(key, [])
        if items:
            lines.append(f"## {title}")
            lines.extend(f"- `{p}`" for p in items[:15])
            lines.append("")
    return "\n".join(lines).rstrip()


def main() -> int:
    parser = argparse.ArgumentParser(description="Low-token repo context & OSS guardrail toolchain probe.")
    parser.add_argument("--root", default=".", help="Repository root")
    parser.add_argument("--max-files", type=int, default=5000)
    parser.add_argument("--format", choices=("md", "json"), default="md")
    args = parser.parse_args()
    rep = scan_repository(Path(args.root), max_files=args.max_files)
    print(json.dumps(rep, ensure_ascii=False, indent=2) if args.format == "json" else format_markdown(rep))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
