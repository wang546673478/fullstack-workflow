#!/usr/bin/env python3
"""Zero-dependency repository context, worktree safety & OSS guardrail readiness gate (<0.4s, stdlib-only).

1. Detects tech stacks (root + nested subdirs), governance/SSOT docs (`AGENTS.md`, nested `**/AGENTS.md`,
   `docs/vision.md`, `docs/project-charter.md`, `docs/progress.md`), and `engineering-manifest.json`.
2. Checks Git worktree hygiene, `.git/index.lock`, partial staging (`MM`/`RM`), installed `.git/hooks/pre-commit`,
   and recent (<10m) dirty-file timestamps to prevent concurrent-session collisions.
3. Probes required OSS guardrail CLIs across `PATH`, `~/.cargo/bin`, AND workspace `node_modules/.bin`,
   plus repo guardrail config files.
4. `--verify-ready` hard gate: exits `1` if ANY required OSS tool or guardrail config for the detected
   project stacks is missing or if Git pre-commit hooks are not installed, printing exact auto-install
   commands so AI installs and re-verifies (`exit 0`) BEFORE touching any business code.
"""
from __future__ import annotations

import argparse
import json
import os
import platform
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
    "lefthook.yml", ".pre-commit-config.yaml", "biome.json", "biome.jsonc", ".oxlintrc.json",
    "ruff.toml", "clippy.toml", ".jscpd.json", "sgconfig.yml", "knip.json", ".ls-lint.yml",
    ".dependency-cruiser.cjs", ".dependency-cruiser.js", "tach.toml", "lychee.toml", "atlas.hcl",
}

# (tool_id, candidate_binaries, required_for_stacks, purpose)
# required_for_stacks: "ALL" = always required for any git repo; otherwise set of stack names.
OSS_TOOLS: tuple[tuple[str, tuple[str, ...], str | set[str], str], ...] = (
    ("lefthook", ("lefthook",), "ALL", "Staged-file Git hook runner (`{staged_files}` whole-file hard gate)"),
    ("gitleaks", ("gitleaks", "secretlint"), "ALL", "Hard secret/credential scanner (`gitleaks` or `secretlint`)"),
    ("ls-lint", ("ls-lint",), "ALL", "Symmetric top-level directory & filename whitelist gate"),
    ("jscpd", ("jscpd",), "ALL", "150+ lang token-normalized duplicate code detector"),
    ("ast-grep", ("ast-grep", "sg"), "ALL", "Whole-repo AST negative-scope architecture rules"),
    ("lychee", ("lychee",), "ALL", "Offline Markdown & `AGENTS.md` / SSOT link & anchor verifier"),
    ("biome", ("biome",), {"Node/JS/TS"}, "TS/JS cognitive complexity (<=20) & `noBarrelFile` hard gate"),
    ("oxlint", ("oxlint",), {"Node/JS/TS"}, "TS/JS control-flow nesting (`max-depth <= 4`) & React hook gate"),
    ("knip", ("knip",), {"Node/JS/TS"}, "TS/JS dead files, dead exports & 0-caller shell gate"),
    ("depcruise", ("depcruise",), {"Node/JS/TS"}, "TS/JS feature boundary & acyclic DAG (`no-circular`) gate"),
    ("clippy", ("cargo-clippy", "cargo"), {"Rust"}, "Rust `-F dead_code`, `excessive_nesting` & `cognitive_complexity`"),
    ("cargo-modules", ("cargo-modules",), {"Rust"}, "Rust compiler-semantic domain DAG (`--acyclic`) checker"),
    ("ruff", ("ruff",), {"Python"}, "Python `F401/F841 --ignore-noqa` & `PLR1702` nesting-depth gate"),
    ("complexipy", ("complexipy",), {"Python"}, "Python Rust-native cognitive complexity (<=20) gate"),
    ("tach", ("tach",), {"Python"}, "Python module boundary & acyclic DAG checker (when multi-module)"),
    ("golangci-lint", ("golangci-lint",), {"Go"}, "Go `gocognit`, `nestif` & `nolintlint` hard gate"),
)

REPO_GUARDRAIL_FILES = {
    "lefthook.yml", ".pre-commit-config.yaml", "biome.json", "biome.jsonc", ".oxlintrc.json",
    "ruff.toml", "clippy.toml", ".jscpd.json", "sgconfig.yml", "knip.json", "knip.jsonc",
    ".ls-lint.yml", ".dependency-cruiser.cjs", ".dependency-cruiser.js", "tach.toml",
    "lychee.toml", "eslint.config.js", "eslint.config.mjs", "atlas.hcl",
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


def _find_in_dirs(bin_dirs: list[Path], bin_name: str) -> str | None:
    exts = (".cmd", ".exe", "") if os.name == "nt" else ("",)
    for bdir in bin_dirs:
        for ext in exts:
            cand = bdir / f"{bin_name}{ext}"
            if cand.is_file():
                return cand.as_posix()
    return None


def _build_auto_install_commands(missing_required_ids: set[str], pkg_dirs: list[Path], root: Path) -> list[str]:
    cmds: list[str] = []
    is_win = platform.system().lower().startswith("win")
    is_mac = platform.system().lower() == "darwin"

    sys_pkgs: list[str] = []
    if "gitleaks" in missing_required_ids:
        sys_pkgs.append("Gitleaks.Gitleaks" if is_win else "gitleaks")
    if "lychee" in missing_required_ids:
        sys_pkgs.append("lycheeverse.lychee" if is_win else "lychee")
    if "lefthook" in missing_required_ids and not pkg_dirs:
        sys_pkgs.append("EvilMartians.Lefthook" if is_win else "lefthook")
    if sys_pkgs:
        if is_win:
            cmds.extend(
                f"winget install --id {pkg} -e --accept-source-agreements --accept-package-agreements"
                for pkg in sys_pkgs
            )
        elif is_mac:
            cmds.append(f"brew install {' '.join(sys_pkgs)}")

    npm_map = {
        "lefthook": "lefthook",
        "ls-lint": "@ls-lint/ls-lint",
        "jscpd": "jscpd",
        "ast-grep": "@ast-grep/cli",
        "biome": "@biomejs/biome",
        "oxlint": "oxlint",
        "knip": "knip",
        "depcruise": "dependency-cruiser",
    }
    npm_needed = [npm_map[t] for t in npm_map if t in missing_required_ids]
    if npm_needed:
        target_pkg_dir = pkg_dirs[0] if pkg_dirs else root
        rel_dir = target_pkg_dir.relative_to(root).as_posix() if target_pkg_dir != root else "."
        prefix_arg = f"--prefix {rel_dir} " if rel_dir != "." else ""
        cmds.append(f"npm {prefix_arg}install -D {' '.join(npm_needed)}")

    py_needed = [t for t in ("ruff", "complexipy", "tach") if t in missing_required_ids]
    if py_needed:
        if shutil.which("uv"):
            cmds.extend(f"uv tool install {t}" for t in py_needed)
        else:
            cmds.append(f"python -m pip install {' '.join(py_needed)}")

    if "cargo-modules" in missing_required_ids:
        if shutil.which("cargo-binstall"):
            cmds.append("cargo binstall -y cargo-modules")
        else:
            cmds.append("cargo install cargo-modules --locked")

    if "golangci-lint" in missing_required_ids:
        cmds.append("winget install GolangCI.golangci-lint" if is_win else "brew install golangci-lint")
    return cmds


def probe_oss_tools(
    root: Path,
    pkg_dirs: list[Path],
    found_guardrail_configs: list[str],
    detected_stacks: list[str],
    py_code_count: int,
) -> dict[str, Any]:
    local_node_bins = [d / "node_modules" / ".bin" for d in pkg_dirs if (d / "node_modules" / ".bin").is_dir()]
    extra_user_bins = [
        p for p in (
            Path.home() / ".cargo" / "bin",
            Path.home() / ".local" / "bin",
            Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft" / "WinGet" / "Links" if os.name == "nt" else Path("/nonexistent"),
        ) if p.is_dir()
    ]
    stack_set = set(detected_stacks)
    installed, missing_required, missing_optional = [], [], []

    for label, bins, req_stacks, purpose in OSS_TOOLS:
        is_required = req_stacks == "ALL" or bool(stack_set & set(req_stacks))
        # `tach` is only required when Python is a multi-file package (>=5 py files)
        if label == "tach" and py_code_count < 5:
            is_required = False
        if not is_required and req_stacks != "ALL" and not (stack_set & set(req_stacks)):
            continue

        hit = next((b for b in bins if shutil.which(b)), None)
        source = "PATH"
        if not hit and extra_user_bins:
            for b in bins:
                uhit = _find_in_dirs(extra_user_bins, b)
                if uhit:
                    hit, source = uhit, "user-bin"
                    break
        if not hit and local_node_bins:
            for b in bins:
                lhit = _find_in_dirs(local_node_bins, b)
                if lhit:
                    try:
                        hit = Path(lhit).relative_to(root).as_posix()
                    except ValueError:
                        hit = lhit
                    source = "node_modules/.bin"
                    break

        entry = {"tool": label, "bin": hit, "source": source if hit else None, "required": is_required, "purpose": purpose}
        if hit:
            installed.append(entry)
        elif is_required:
            missing_required.append(entry)
        else:
            missing_optional.append(entry)

    missing_ids = {x["tool"] for x in missing_required}
    auto_cmds = _build_auto_install_commands(missing_ids, pkg_dirs, root)
    runners = [r for r in ("npx", "uv", "uvx", "winget", "cargo") if shutil.which(r)]
    return {
        "installed": installed,
        "missing_required": missing_required,
        "missing_optional": missing_optional,
        "auto_install_commands": auto_cmds,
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
    lock_path = Path(lock_out) if Path(lock_out).is_absolute() else (root / lock_out)
    has_index_lock = lock_path.exists()

    hooks_out = subprocess.run(
        ["git", "rev-parse", "--git-path", "hooks/pre-commit"],
        cwd=root, capture_output=True, text=True, encoding="utf-8", errors="replace",
    ).stdout.strip()
    hook_path = Path(hooks_out) if Path(hooks_out).is_absolute() else (root / hooks_out)
    has_pre_commit_hook = hook_path.is_file()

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
        "has_pre_commit_hook": has_pre_commit_hook,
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


def evaluate_readiness_blockers(rep: dict[str, Any]) -> list[str]:
    blockers: list[str] = []
    gw = rep.get("git_worktree", {})
    og = rep["oss_guardrails"]
    stacks = set(rep["detected_stacks"])
    cfg_names = {Path(c).name.lower() for c in og["repo_guardrail_configs"]}

    if gw.get("has_index_lock"):
        blockers.append("Active `.git/index.lock` present — concurrent Git mutation in progress.")
    for item in og["missing_required"]:
        blockers.append(f"Missing required OSS guardrail CLI: `{item['tool']}` ({item['purpose']}).")

    required_cfgs = [
        ("lefthook.yml", {"lefthook.yml", ".pre-commit-config.yaml"}, "Staged hook runner config"),
        (".ls-lint.yml", {".ls-lint.yml"}, "Symmetric top-level directory whitelist config"),
        (".jscpd.json", {".jscpd.json"}, "Whole-repo clone detection config"),
        ("sgconfig.yml", {"sgconfig.yml"}, "Whole-repo AST negative-scope config"),
    ]
    if "Node/JS/TS" in stacks:
        required_cfgs.extend([
            ("biome.json", {"biome.json", "biome.jsonc"}, "Biome cognitive complexity & `noBarrelFile` config"),
            ("knip.json", {"knip.json", "knip.jsonc"}, "Knip dead-export & 0-caller config"),
            (".dependency-cruiser.cjs", {".dependency-cruiser.cjs", ".dependency-cruiser.js"}, "Frontend DAG & feature-isolation config"),
        ])
    if "Rust" in stacks:
        required_cfgs.append(("clippy.toml", {"clippy.toml"}, "Rust `excessive-nesting-threshold` & `cognitive-complexity-threshold` config"))
    if "Python" in stacks:
        required_cfgs.append(("ruff.toml", {"ruff.toml", "pyproject.toml"}, "Python Ruff `PLR1702` nesting & lint config"))

    for label, accepted, why in required_cfgs:
        if not (cfg_names & accepted):
            blockers.append(f"Missing required guardrail config `{label}` ({why}).")

    if gw.get("is_git") and not gw.get("has_pre_commit_hook"):
        blockers.append("Git `.git/hooks/pre-commit` is NOT installed — run `npx lefthook install` (or `lefthook install`).")
    return blockers


def scan_repository(root: Path, max_files: int = 5000) -> dict[str, Any]:
    root = root.resolve()
    role_counts: Counter[str] = Counter()
    ext_counts: Counter[str] = Counter()
    by_role: dict[str, list[str]] = defaultdict(list)
    nested_agents_md: list[str] = []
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
            if "/" in rel:
                nested_agents_md.append(rel)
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
    oss = probe_oss_tools(root, pkg_dirs, guardrail_configs, stacks, py_code_count=ext_counts[".py"])
    rep: dict[str, Any] = {
        "root": str(root),
        "total_scanned_files": total,
        "truncated": truncated,
        "detected_stacks": stacks,
        "ssot_presence": {
            "vision_md": (root / "docs" / "vision.md").is_file() or (root / "vision.md").is_file(),
            "project_charter_md": (root / "docs" / "project-charter.md").is_file(),
            "progress_md": (root / "docs" / "progress.md").is_file(),
            "root_agents_md": (root / "AGENTS.md").is_file(),
            "nested_agents_md": nested_agents_md,
        },
        "engineering_workflow_bound": has_ew_manifest or has_ew_marker,
        "git_worktree": probe_git_worktree(root),
        "role_counts": dict(role_counts),
        "top_extensions": dict(ext_counts.most_common(8)),
        "key_files": {k: by_role[k] for k in ("rule", "doc", "migration", "config") if by_role.get(k)},
        "excluded_secret_files_count": len(skipped_secrets),
        "oss_guardrails": oss,
    }
    rep["readiness_blockers"] = evaluate_readiness_blockers(rep)
    rep["guardrails_ready"] = len(rep["readiness_blockers"]) == 0
    return rep


def format_markdown(rep: dict[str, Any], verify_ready: bool = False) -> str:
    og = rep["oss_guardrails"]
    gw = rep.get("git_worktree", {})
    ssot = rep["ssot_presence"]
    installed_str = ", ".join(
        f"`{x['tool']}` ({x['bin']})" if x.get("source") == "node_modules/.bin" else f"`{x['tool']}`"
        for x in og["installed"]
    ) or "None"
    missing_req_str = ", ".join(f"`{x['tool']}`" for x in og["missing_required"]) or "None"
    cfg_str = ", ".join(f"`{c}`" for c in og["repo_guardrail_configs"]) or "None"
    gate_badge = "READY (PASS)" if rep["guardrails_ready"] else "NOT READY (AUTO-INSTALL REQUIRED BEFORE CODING)"

    lines = [
        f"# Repository Context & OSS Guardrail Probe: `{Path(rep['root']).name}`",
        "",
        f"- **Guardrail Readiness**: **{gate_badge}**",
        f"- **Scanned**: `{rep['total_scanned_files']}`{' (truncated)' if rep['truncated'] else ''} | **Stacks**: {', '.join(rep['detected_stacks']) or 'None'} | **Excluded Secrets**: `{rep['excluded_secret_files_count']}`",
    ]
    if gw.get("is_git"):
        clean = (gw["staged"] + gw["unstaged_tracked"] + gw["untracked"]) == 0
        state = "CLEAN" if clean else f"DIRTY (staged={gw['staged']}, unstaged={gw['unstaged_tracked']}, partial={gw['partially_staged']}, untracked={gw['untracked']})"
        hook_str = "Installed" if gw.get("has_pre_commit_hook") else "MISSING (`npx lefthook install`)"
        lines.append(f"- **Git Worktree**: `{gw['branch']}@{gw['head']}` — `{state}` | **Pre-Commit Hook**: `{hook_str}`")
        for alert in gw.get("alerts", []):
            lines.append(f"- **[WORKTREE ALERT]**: {alert}")

    nested_str = f" | **Nested `AGENTS.md`**: {', '.join(f'`{p}`' for p in ssot['nested_agents_md'])} *(verify links with `lychee --offline`!)*" if ssot["nested_agents_md"] else ""
    lines.extend([
        f"- **SSOT Health**: `vision.md`={'OK' if ssot['vision_md'] else 'MISSING'} | `project-charter.md`={'OK' if ssot['project_charter_md'] else 'MISSING'} | `progress.md`={'OK' if ssot['progress_md'] else 'MISSING'} | `AGENTS.md`={'OK' if ssot['root_agents_md'] else 'MISSING'}{nested_str}",
        f"- **`engineering-manifest.json` Bound**: `{'YES (Use 7-Rule Bridge OR 4-Step Clean Decommission)' if rep['engineering_workflow_bound'] else 'No'}`",
        f"- **Repo Guardrail Configs (Root + Nested)**: {cfg_str}",
        f"- **OSS Tools Ready**: {installed_str}",
        f"- **Required OSS Tools Missing**: {missing_req_str}",
        "",
    ])

    if rep["readiness_blockers"]:
        lines.append("## [ACTION REQUIRED] Missing Hard Guardrails (AI Must Auto-Install & Re-Verify Before Coding)")
        for b in rep["readiness_blockers"]:
            lines.append(f"- [BLOCKER] {b}")
        if og["auto_install_commands"]:
            lines.append("")
            lines.append("### Suggested Auto-Install Commands")
            lines.append("```bash")
            lines.extend(og["auto_install_commands"])
            lines.append("```")
        lines.append("")

    for key, title in (("rule", "Governance & Rule Files"), ("doc", "Docs & SSOT"), ("migration", "Migrations & Schema"), ("config", "Key Configs")):
        items = rep["key_files"].get(key, [])
        if items:
            lines.append(f"## {title}")
            lines.extend(f"- `{p}`" for p in items[:15])
            lines.append("")
    return "\n".join(lines).rstrip()


def main() -> int:
    parser = argparse.ArgumentParser(description="Low-token repo context, worktree safety & OSS guardrail readiness gate.")
    parser.add_argument("--root", default=".", help="Repository root")
    parser.add_argument("--max-files", type=int, default=5000)
    parser.add_argument("--verify-ready", action="store_true", help="Exit 1 if any required OSS guardrail CLI, config, or Git pre-commit hook is missing")
    parser.add_argument("--format", choices=("md", "json"), default="md")
    args = parser.parse_args()
    rep = scan_repository(Path(args.root), max_files=args.max_files)
    print(json.dumps(rep, ensure_ascii=False, indent=2) if args.format == "json" else format_markdown(rep, verify_ready=args.verify_ready))
    if args.verify_ready and not rep["guardrails_ready"]:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
