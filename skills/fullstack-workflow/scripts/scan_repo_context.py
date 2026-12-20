#!/usr/bin/env python3
"""Zero-config, read-only repository inventory and dependency context scanner.

Replaces heavy manifest-dependent scanners with an instant (<0.5s) stdlib scan:
- Prunes dependency/build directories (.git, node_modules, target, venv, dist, etc.)
- Blocks symlinks & Windows reparse points to prevent infinite loops or root escapes
- Excludes secret files (.env*, *.pem, *.key, credentials*) from content reads
- Classifies files into: rule, doc, migration, test, config, lock, source, asset
- Detects stack/entrypoints and extracts fast Python AST / JS-TS / Rust / Go imports
"""
from __future__ import annotations

import argparse
import ast
import json
import os
import re
import stat
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

PRUNE_DIRS = {
    ".git", ".hg", ".svn", "node_modules", ".next", ".nuxt", "dist", "build",
    "out", "target", ".venv", "venv", "env", "__pycache__", ".pytest_cache",
    ".mypy_cache", ".ruff_cache", ".turbo", ".cache", "coverage", ".idea", ".vscode",
}
SECRET_PATTERNS = (
    re.compile(r"^\.env($|\.(?!example$|sample$|template$).+)", re.I),
    re.compile(r".*\.(pem|key|p12|pfx|keystore|jks)$", re.I),
    re.compile(r"^(id_rsa|id_ed25519|credentials\.json|secrets?\.(ya?ml|json))$", re.I),
)
RULE_FILES = {
    "agents.md", "gemini.md", "claude.md", ".cursorrules", "engineering-manifest.json",
}
LOCK_FILES = {
    "package-lock.json", "pnpm-lock.yaml", "yarn.lock", "bun.lockb", "bun.lock",
    "poetry.lock", "uv.lock", "Pipfile.lock", "Cargo.lock", "go.sum", "composer.lock",
}
CONFIG_FILES = {
    "package.json", "tsconfig.json", "pyproject.toml", "requirements.txt",
    "Cargo.toml", "go.mod", "docker-compose.yml", "docker-compose.yaml",
    "Dockerfile", "prisma/schema.prisma", "drizzle.config.ts", "vite.config.ts",
    "next.config.js", "next.config.mjs", "next.config.ts", ".env.example",
}
SOURCE_EXTS = {
    ".py", ".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".rs", ".go", ".java", ".vue", ".svelte",
}
JS_IMPORT_RE = re.compile(r"""(?:import|export)\s+(?:[^'"]*?\s+from\s+)?['"]([^'"]+)['"]|require\(\s*['"]([^'"]+)['"]\s*\)""")
RUST_USE_RE = re.compile(r"^\s*(?:pub\s+)?(?:use|mod)\s+([a-zA-Z0-9_:]+)", re.M)
GO_IMPORT_RE = re.compile(r'"([^"]+)"')


def is_reparse_or_link(entry_path: Path) -> bool:
    try:
        st = os.lstat(entry_path)
    except OSError:
        return True
    if stat.S_ISLNK(st.st_mode):
        return True
    file_attrs = getattr(st, "st_file_attributes", 0)
    reparse_flag = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x0400)
    return bool(file_attrs & reparse_flag)


def is_secret_file(name: str) -> bool:
    return any(p.match(name) for p in SECRET_PATTERNS)


def classify_file(rel_posix: str, name: str, ext: str) -> str:
    lower_name = name.lower()
    lower_rel = rel_posix.lower()
    if lower_name in RULE_FILES or lower_rel.startswith((".cursor/rules/", ".agents/", ".github/instructions/")):
        return "rule"
    if name in LOCK_FILES or lower_name in {x.lower() for x in LOCK_FILES}:
        return "lock"
    if "migration" in lower_rel or lower_rel.endswith((".sql", "schema.prisma")):
        return "migration"
    if (
        lower_rel.startswith(("tests/", "test/", "__tests__/"))
        or ".test." in lower_name
        or ".spec." in lower_name
        or lower_name.startswith("test_")
        or lower_name.endswith("_test.go")
    ):
        return "test"
    if ext in {".md", ".mdx", ".txt", ".rst"} or lower_rel.startswith("docs/"):
        return "doc"
    if rel_posix in CONFIG_FILES or lower_name in {x.lower() for x in CONFIG_FILES} or ext in {".json", ".toml", ".yaml", ".yml"}:
        return "config"
    if ext in SOURCE_EXTS:
        return "source"
    return "asset"


def extract_imports(path: Path, ext: str) -> list[str]:
    try:
        text = path.read_text(encoding="utf-8", errors="ignore")[:32768]
    except OSError:
        return []
    found: list[str] = []
    if ext == ".py":
        try:
            tree = ast.parse(text)
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    found.extend(alias.name for alias in node.names)
                elif isinstance(node, ast.ImportFrom) and node.module:
                    prefix = "." * node.level
                    found.append(f"{prefix}{node.module}")
        except SyntaxError:
            pass
    elif ext in {".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".vue", ".svelte"}:
        for m in JS_IMPORT_RE.finditer(text):
            target = m.group(1) or m.group(2)
            if target:
                found.append(target)
    elif ext == ".rs":
        found.extend(m.group(1) for m in RUST_USE_RE.finditer(text))
    elif ext == ".go":
        found.extend(m.group(1) for m in GO_IMPORT_RE.finditer(text[:4096]))
    dedup: list[str] = []
    seen = set()
    for item in found:
        if item not in seen:
            seen.add(item)
            dedup.append(item)
    return dedup[:12]


def scan_repository(root: Path, max_files: int = 5000, max_import_files: int = 120) -> dict[str, Any]:
    root = root.resolve()
    role_counts: Counter[str] = Counter()
    ext_counts: Counter[str] = Counter()
    by_role: dict[str, list[str]] = defaultdict(list)
    skipped_secrets: list[str] = []
    imports_map: dict[str, list[str]] = {}
    has_engineering_manifest = False
    has_ew_marker_in_agents = False

    total_files = 0
    truncated = False

    for cur_dir, dirnames, filenames in os.walk(root, topdown=True, followlinks=False):
        cur_path = Path(cur_dir)
        kept_dirs = []
        for d in sorted(dirnames):
            if d in PRUNE_DIRS:
                continue
            dp = cur_path / d
            if is_reparse_or_link(dp):
                continue
            kept_dirs.append(d)
        dirnames[:] = kept_dirs

        for fname in sorted(filenames):
            if total_files >= max_files:
                truncated = True
                break
            fpath = cur_path / fname
            if is_reparse_or_link(fpath):
                continue
            rel = fpath.relative_to(root).as_posix()
            if fname == "engineering-manifest.json":
                has_engineering_manifest = True
            if is_secret_file(fname):
                skipped_secrets.append(rel)
                continue

            total_files += 1
            ext = fpath.suffix.lower()
            role = classify_file(rel, fname, ext)
            role_counts[role] += 1
            if ext:
                ext_counts[ext] += 1
            if len(by_role[role]) < 40:
                by_role[role].append(rel)

            if fname.lower() == "agents.md":
                try:
                    head = fpath.read_text(encoding="utf-8", errors="ignore")[:8192]
                    if "<!-- engineering-workflow:start -->" in head:
                        has_ew_marker_in_agents = True
                except OSError:
                    pass

            if role == "source" and len(imports_map) < max_import_files:
                imps = extract_imports(fpath, ext)
                if imps:
                    imports_map[rel] = imps
        if truncated:
            break

    stacks: list[str] = []
    if (root / "package.json").is_file() or ext_counts[".ts"] or ext_counts[".tsx"] or ext_counts[".js"]:
        stacks.append("Node/JS/TS")
    if (root / "pyproject.toml").is_file() or (root / "requirements.txt").is_file() or ext_counts[".py"]:
        stacks.append("Python")
    if (root / "Cargo.toml").is_file() or ext_counts[".rs"]:
        stacks.append("Rust")
    if (root / "go.mod").is_file() or ext_counts[".go"]:
        stacks.append("Go")

    return {
        "root": str(root),
        "total_scanned_files": total_files,
        "truncated": truncated,
        "detected_stacks": stacks,
        "engineering_workflow_bound": has_engineering_manifest or has_ew_marker_in_agents,
        "role_counts": dict(role_counts),
        "top_extensions": dict(ext_counts.most_common(10)),
        "key_files": {k: by_role[k] for k in ("rule", "doc", "migration", "config") if by_role.get(k)},
        "excluded_secret_files_count": len(skipped_secrets),
        "sample_imports": imports_map,
    }


def format_markdown(report: dict[str, Any]) -> str:
    lines = [
        f"# Repository Context Snapshot: `{Path(report['root']).name}`",
        "",
        f"- **Scanned Files**: `{report['total_scanned_files']}`{' (truncated at limit)' if report['truncated'] else ''}",
        f"- **Detected Stacks**: {', '.join(report['detected_stacks']) or 'None detected'}",
        f"- **`engineering-manifest.json` Bound**: `{'YES (Activate 7-Rule Compatibility Bridge!)' if report['engineering_workflow_bound'] else 'No'}`",
        f"- **Excluded Secret Files**: `{report['excluded_secret_files_count']}` (never read)",
        f"- **Role Breakdown**: " + ", ".join(f"`{k}`={v}" for k, v in sorted(report["role_counts"].items())),
        "",
    ]
    for role_key, title in (("rule", "Governance & Rule Files"), ("doc", "Documentation & SSOT Files"), ("migration", "Schema & Migration Files"), ("config", "Key Configs")):
        items = report["key_files"].get(role_key, [])
        if items:
            lines.append(f"## {title}")
            for item in items[:20]:
                lines.append(f"- `{item}`")
            lines.append("")
    if report["sample_imports"]:
        lines.append("## Sample Source Dependency Map (Top Files)")
        for src, imps in list(report["sample_imports"].items())[:25]:
            lines.append(f"- `{src}` → {', '.join(f'`{i}`' for i in imps[:6])}")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Fast zero-config read-only repository context scanner.")
    parser.add_argument("--root", default=".", help="Repository root directory")
    parser.add_argument("--format", choices=("md", "json"), default="md", help="Output format")
    parser.add_argument("--max-files", type=int, default=5000, help="Max files to scan")
    args = parser.parse_args()

    root = Path(args.root)
    if not root.is_dir():
        raise SystemExit(f"ERROR: Root directory not found: {root}")
    report = scan_repository(root, max_files=args.max_files)
    if args.format == "json":
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(format_markdown(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
