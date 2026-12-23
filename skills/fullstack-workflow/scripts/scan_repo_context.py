#!/usr/bin/env python3
"""Zero-dependency repository context, worktree safety & OSS guardrail probe (<0.4s, stdlib-only).

Gives AI agents a low-token read-only snapshot without dumping source code or parsing ASTs:
1. Detects tech stacks (root + nested workspace subdirs), governance/SSOT docs (`AGENTS.md`,
   `docs/vision.md`, `docs/progress.md`), and `engineering-manifest.json` binding.
2. Checks Git worktree hygiene, `.git/index.lock`, partial staging (`MM`/`RM`), and recent (<10m)
   dirty-file timestamps to warn immediately if another background session is editing the tree.
3. Safely skips `.env*`/keys and symlink/junction reparse points (no Windows infinite loops).
4. Probes OSS guardrail CLIs across `PATH` AND workspace `node_modules/.bin`, plus nested repo
   guardrail config files (`backend/clippy.toml`, `frontend/biome.json`, `lefthook.yml`, etc.).
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import stat
import subprocess
import time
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
REPO_GUARDRAIL_FILES = {
    "lefthook.yml", ".pre-commit-config.yaml", "biome.json", "biome.jsonc",
    "ruff.toml", "clippy.toml", ".jscpd.json", "sgconfig.yml", "knip.json",
    "knip.jsonc", "eslint.config.js", "eslint.config.mjs", ".eslintrc.json", "atlas.hcl",
}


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


def _find_local_node_bin(bin_dirs: list[Path], bin_name: str) -> str | None:
    exts = (".cmd", ".exe", "") if os.name == "nt" else ("",)
    for bdir in bin_dirs:
        for ext in exts:
            cand = bdir / f"{bin_name}{ext}"
            if cand.is_file():
                return cand.as_posix()
    return None


def probe_oss_tools(root: Path, pkg_dirs: list[Path], found_guardrail_configs: list[str]) -> dict[str, Any]:
    local_bins = [d / "node_modules" / ".bin" for d in pkg_dirs if (d / "node_modules" / ".bin").is_dir()]
    installed, missing = [], []
    for label, bins, purpose in OSS_TOOLS:
        hit = next((b for b in bins if shutil.which(b)), None)
        source = "PATH"
        if not hit and local_bins:
            for b in bins:
                local_hit = _find_local_node_bin(local_bins, b)
                if local_hit:
                    try:
                        hit = Path(local_hit).relative_to(root).as_posix()
                    except ValueError:
                        hit = local_hit
                    source = "node_modules/.bin"
                    break
        if hit:
            installed.append({"tool": label, "bin": hit, "source": source, "purpose": purpose})
        else:
            missing.append({"tool": label, "bin": None, "purpose": purpose})
    runners = [r for r in ("npx", "uvx", "winget", "cargo") if shutil.which(r)]
    return {
        "installed_on_path": installed,
        "missing_on_path": missing,
        "bootstrap_runners": runners,
        "repo_guardrail_configs": sorted(found_guardrail_configs),
    }


def probe_git_worktree(root: Path, recent_window_sec: int = 600) -> dict[str, Any]:
    res = subprocess.run(
        ["git", "rev-parse", "--is-inside-work-tree"],
        cwd=root, capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    if res.returncode != 0 or res.stdout.strip() != "true":
        return {"is_git": False}

    branch = subprocess.run(
        ["git", "rev-parse", "--abbrev-ref", "HEAD"],
        cwd=root, capture_output=True, text=True, encoding="utf-8", errors="replace",
    ).stdout.strip()
    head = subprocess.run(
        ["git", "rev-parse", "--short", "HEAD"],
        cwd=root, capture_output=True, text=True, encoding="utf-8", errors="replace",
    ).stdout.strip()
    lock_out = subprocess.run(
        ["git", "rev-parse", "--git-path", "index.lock"],
        cwd=root, capture_output=True, text=True, encoding="utf-8", errors="replace",
    ).stdout.strip()
    lock_path = (root / lock_out) if lock_out else (root / ".git" / "index.lock")
    has_index_lock = lock_path.exists()

    porcelain = subprocess.run(
        ["git", "status", "--porcelain=v1", "-uall"],
        cwd=root, capture_output=True, text=True, encoding="utf-8", errors="replace",
    ).stdout
    staged, unstaged, untracked, partial = 0, 0, 0, 0
    recent_dirty: list[str] = []
    now = time.time()

    for line in porcelain.splitlines():
        if len(line) < 4:
            continue
        xy, raw_p = line[:2], line[3:].strip().strip('"')
        if " -> " in raw_p:
            raw_p = raw_p.split(" -> ", 1)[1].strip('"')
        if xy == "??":
            untracked += 1
        else:
            if xy[0] != " ":
                staged += 1
            if xy[1] != " ":
                unstaged += 1
            if xy[0] != " " and xy[1] != " ":
                partial += 1
        fp = root / raw_p
        try:
            if fp.is_file() and (now - fp.stat().st_mtime) <= recent_window_sec:
                recent_dirty.append(raw_p)
        except OSError:
            pass

    alerts: list[str] = []
    if has_index_lock:
        alerts.append("ACTIVE `.git/index.lock` detected — another Git process/session is mutating this worktree NOW!")
    if recent_dirty:
        alerts.append(
            f"{len(recent_dirty)} dirty file(s) modified in last 10m (possible concurrent `/goal` or sibling session — verify before editing!)"
        )
    if partial:
        alerts.append(f"{partial} partially-staged (`MM`/`RM`) file(s) — working tree differs from staged index!")

    return {
        "is_git": True,
        "branch": branch,
        "head": head,
        "has_index_lock": has_index_lock,
        "staged": staged,
        "unstaged_tracked": unstaged,
        "untracked": untracked,
        "partially_staged": partial,
        "recent_dirty_10m_count": len(recent_dirty),
        "alerts": alerts,
    }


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
    guardrail_configs: list[str] = []
    pkg_dirs: list[Path] = [root] if (root / "package.json").is_file() else []
    has_pkg_json, has_py_cfg, has_cargo, has_go_mod = False, False, False, False
    total, truncated = 0, False

    for fp, fname, rel in _iter_repo_files(root):
        if total >= max_files:
            truncated = True
            break
        low = fname.lower()
        if low == "engineering-manifest.json":
            has_ew_manifest = True
        if is_secret_file(fname):
            skipped_secrets.append(rel)
            continue
        total += 1
        if low in REPO_GUARDRAIL_FILES:
            guardrail_configs.append(rel)
        if low == "package.json":
            has_pkg_json = True
            if fp.parent not in pkg_dirs:
                pkg_dirs.append(fp.parent)
        elif low in {"pyproject.toml", "requirements.txt"}:
            has_py_cfg = True
        elif low == "cargo.toml":
            has_cargo = True
        elif low == "go.mod":
            has_go_mod = True

        ext = fp.suffix.lower()
        role = classify_file(rel, fname, ext)
        role_counts[role] += 1
        if ext:
            ext_counts[ext] += 1
        if len(by_role[role]) < 30:
            by_role[role] += [rel]
        if low == "agents.md":
            try:
                if "<!-- engineering-workflow:start -->" in fp.read_text(encoding="utf-8", errors="ignore")[:8192]:
                    has_ew_marker = True
            except OSError:
                pass

    stacks = [
        name for name, matched in (
            ("Node/JS/TS", has_pkg_json or bool(ext_counts[".ts"] + ext_counts[".tsx"] + ext_counts[".js"])),
            ("Python", has_py_cfg or bool(ext_counts[".py"])),
            ("Rust", has_cargo or bool(ext_counts[".rs"])),
            ("Go", has_go_mod or bool(ext_counts[".go"])),
        ) if matched
    ]
    return {
        "root": str(root),
        "total_scanned_files": total,
        "truncated": truncated,
        "detected_stacks": stacks,
        "has_vision_md": (root / "docs" / "vision.md").is_file() or (root / "vision.md").is_file(),
        "engineering_workflow_bound": has_ew_manifest or has_ew_marker,
        "git_worktree": probe_git_worktree(root),
        "role_counts": dict(role_counts),
        "top_extensions": dict(ext_counts.most_common(8)),
        "key_files": {k: by_role[k] for k in ("rule", "doc", "migration", "config") if by_role.get(k)},
        "excluded_secret_files_count": len(skipped_secrets),
        "oss_guardrails": probe_oss_tools(root, pkg_dirs, guardrail_configs),
    }


def format_markdown(rep: dict[str, Any]) -> str:
    og = rep["oss_guardrails"]
    gw = rep.get("git_worktree", {})
    installed_str = ", ".join(
        f"`{x['tool']}` ({x['bin']})" if x.get("source") == "node_modules/.bin" else f"`{x['tool']}`"
        for x in og["installed_on_path"]
    ) or "None"
    missing_str = ", ".join(f"`{x['tool']}`" for x in og["missing_on_path"]) or "None"
    cfg_str = ", ".join(f"`{c}`" for c in og["repo_guardrail_configs"]) or "None"
    lines = [
        f"# Repository Context & OSS Guardrail Probe: `{Path(rep['root']).name}`",
        "",
        f"- **Scanned**: `{rep['total_scanned_files']}`{' (truncated)' if rep['truncated'] else ''} | **Stacks**: {', '.join(rep['detected_stacks']) or 'None'} | **Excluded Secrets**: `{rep['excluded_secret_files_count']}`",
    ]
    if gw.get("is_git"):
        clean = (gw["staged"] + gw["unstaged_tracked"] + gw["untracked"]) == 0
        state = "CLEAN" if clean else f"DIRTY (staged={gw['staged']}, unstaged={gw['unstaged_tracked']}, partial={gw['partially_staged']}, untracked={gw['untracked']})"
        lines.append(f"- **Git Worktree**: `{gw['branch']}@{gw['head']}` — `{state}`")
        for alert in gw.get("alerts", []):
            lines.append(f"- **[WORKTREE ALERT]**: {alert}")
    lines.extend([
        f"- **North-Star `docs/vision.md`**: `{'Present' if rep['has_vision_md'] else 'MISSING (Create <=40L North-Star invariants)'}`",
        f"- **`engineering-manifest.json` Bound**: `{'YES (Use 7-Rule Bridge OR 4-Step Clean Decommission)' if rep['engineering_workflow_bound'] else 'No'}`",
        f"- **Repo Guardrail Configs (Root + Nested)**: {cfg_str}",
        f"- **OSS Tools Ready**: {installed_str}",
        f"- **OSS Tools Missing**: {missing_str} *(Runners: {', '.join(og['bootstrap_runners']) or 'None'} — wire missing tools before large refactors!)*",
        "",
    ])
    for key, title in (("rule", "Governance & Rule Files"), ("doc", "Docs & SSOT"), ("migration", "Migrations & Schema"), ("config", "Key Configs")):
        items = rep["key_files"].get(key, [])
        if items:
            lines.append(f"## {title}")
            lines.extend(f"- `{p}`" for p in items[:15])
            lines.append("")
    return "\n".join(lines).rstrip()


def main() -> int:
    parser = argparse.ArgumentParser(description="Low-token repo context, worktree safety & OSS guardrail probe.")
    parser.add_argument("--root", default=".", help="Repository root")
    parser.add_argument("--max-files", type=int, default=5000)
    parser.add_argument("--format", choices=("md", "json"), default="md")
    args = parser.parse_args()
    rep = scan_repository(Path(args.root), max_files=args.max_files)
    print(json.dumps(rep, ensure_ascii=False, indent=2) if args.format == "json" else format_markdown(rep))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
