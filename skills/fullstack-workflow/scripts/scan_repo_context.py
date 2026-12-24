#!/usr/bin/env python3
"""First-Principles Repo Context, Worktree Safety & Live Canary Readiness Gate (v2.0).

1. Control-Plane Separation: No longer plays cat-and-mouse guessing dozens of in-repo linter
   configs via brittle regexes! Generic complexity/nesting/dead-code/DAG configs live immutably
   inside `skills/fullstack-workflow/configs/` and execute via `run_guardrails.py`.
2. Project-Topology Manifests Only: Requires the repo to declare only project-specific structure
   (`.ls-lint.yml` regex directory whitelist, `sgconfig.yml` rules dir, `knip.json` entrypoints,
   `tach.toml` when multi-module Python exists) plus a 1-line `lefthook.yml` delegating to
   `run_guardrails.py`.
3. Live Canary Self-Verification (`--verify-ready`): Runs sub-second live poison probes through
   `run_guardrails.py` to prove the active toolchain genuinely blocks circular imports, 5-level
   nesting, `# noqa`, and barrel files (catching blinded setups like TS 7 `preCompilationOnly: false`!).
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import platform
import re
import shutil
import stat
import subprocess
import time
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any


def _load_run_guardrails():
    p = Path(__file__).resolve().parent / "run_guardrails.py"
    spec = importlib.util.spec_from_file_location("fw_run_guardrails", p)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


rg_mod = _load_run_guardrails()

PRUNE_DIRS = {
    ".git", ".hg", ".svn", "node_modules", ".next", ".nuxt", "dist", "build",
    "out", "target", ".venv", "venv", "env", "__pycache__", ".pytest_cache",
    ".mypy_cache", ".ruff_cache", ".complexipy_cache", ".jscpd",
    ".turbo", ".cache", "coverage", "vendor", "third_party",
}
DEPRIORITIZED_ASSET_DIRS = {
    "assets", "static", "public", "resources", "media", "images", "img",
    "fonts", "uploads", "fixtures", "snapshots", "artifacts", "evidence", "cards",
}
SECRET_NAMES = {".env", ".env.local", ".env.production", ".env.development", ".env.staging"}
SECRET_EXTS = {".pem", ".key", ".p12", ".pfx", ".keystore", ".jks"}
RULE_NAMES = {"agents.md", "claude.md", "gemini.md", "vision.md", "engineering-manifest.json"}
JS_TS_EXTS = {".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".mts", ".cts", ".vue", ".svelte"}
CODE_EXTS = JS_TS_EXTS | {".py", ".rs", ".go", ".java", ".php"}

CONFIG_NAMES = {
    "package.json", "pyproject.toml", "requirements.txt", "cargo.toml", "go.mod",
    "docker-compose.yml", "docker-compose.yaml", "dockerfile", "makefile",
    "lefthook.yml", ".pre-commit-config.yaml", ".ls-lint.yml", "sgconfig.yml",
    "knip.json", "knip.jsonc", "tach.toml", ".golangci.yml", ".golangci.yaml",
    "guardrails.topology.json", "biome.json", ".oxlintrc.json", "ruff.toml",
    "clippy.toml", ".jscpd.json", ".dependency-cruiser.cjs", "lychee.toml", "atlas.hcl",
}
REPO_GUARDRAIL_FILES = {
    "lefthook.yml", ".pre-commit-config.yaml", ".ls-lint.yml", "sgconfig.yml",
    "knip.json", "knip.jsonc", "tach.toml", ".golangci.yml", ".golangci.yaml",
    "guardrails.topology.json", "biome.json", ".oxlintrc.json", "ruff.toml",
    "clippy.toml", ".jscpd.json", ".dependency-cruiser.cjs", "lychee.toml",
}
NPM_TOOL_PACKAGES = {
    "lefthook": "lefthook",
    "ls-lint": "@ls-lint/ls-lint",
    "jscpd": "jscpd",
    "ast-grep": "@ast-grep/cli",
    "biome": "@biomejs/biome",
    "oxlint": "oxlint",
    "knip": "knip",
    "depcruise": "dependency-cruiser",
}

OSS_TOOLS: tuple[tuple[str, tuple[str, ...], str | set[str], str], ...] = (
    ("lefthook", ("lefthook",), "ALL", "Git hook runner delegating to immutable `run_guardrails.py`"),
    ("gitleaks", ("gitleaks", "secretlint"), "ALL", "Hard secret/credential scanner"),
    ("ls-lint", ("ls-lint",), "ALL", "Symmetric top-level directory & filename regex whitelist"),
    ("jscpd", ("jscpd",), "ALL", "Whole-repo token-normalized duplicate code detector"),
    ("ast-grep", ("ast-grep", "sg"), "ALL", "Whole-repo AST negative-scope architecture rules"),
    ("lychee", ("lychee",), "ALL", "Offline Markdown & `AGENTS.md` / SSOT link verifier"),
    ("biome", ("biome",), {"Node/JS/TS"}, "Control-plane TS/JS cognitive complexity (.ts<=20 / .tsx<=30) & `noBarrelFile`"),
    ("oxlint", ("oxlint",), {"Node/JS/TS"}, "Control-plane TS/JS control-flow nesting (`max-depth <= 4`) & React Hooks"),
    ("knip", ("knip",), {"Node/JS/TS"}, "TS/JS dead files, dead exports & 0-caller shell gate"),
    ("depcruise", ("depcruise",), {"Node/JS/TS"}, "Control-plane TS/JS 3-tier topology & acyclic DAG (`no-circular`)"),
    ("clippy", ("cargo-clippy", "cargo"), {"Rust"}, "Control-plane Rust `-F dead_code`, `nesting <= 6` & `cognitive <= 30`"),
    ("cargo-modules", ("cargo-modules",), {"Rust"}, "Control-plane Rust compiler-semantic 3-tier topology DAG"),
    ("ruff", ("ruff",), {"Python"}, "Control-plane Python `PLR1702 <= 4` (`--ignore-noqa`, all `.py` files)"),
    ("complexipy", ("complexipy",), {"Python"}, "Control-plane Python cognitive complexity (`<= 20`, all `.py` files)"),
    ("tach", ("tach",), {"Python"}, "Python multi-module package boundary & acyclic DAG checker"),
    ("golangci-lint", ("golangci-lint",), {"Go"}, "Go `gocognit`, `nestif` & `nolintlint` hard gate"),
)


def is_reparse_or_link(p: Path) -> bool:
    try:
        st = os.lstat(p)
    except OSError:
        return True
    if stat.S_ISLNK(st.st_mode):
        return True
    return bool(getattr(st, "st_file_attributes", 0) & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x0400))


def is_secret_file(name: str) -> bool:
    low = name.lower()
    if low in SECRET_NAMES or (low.startswith(".env.") and not low.endswith((".example", ".sample", ".template"))):
        return True
    return Path(low).suffix in SECRET_EXTS or low.startswith(("id_rsa", "id_ed25519"))


def classify_file(rel: str, fname: str, ext: str) -> str:
    low, rlow = fname.lower(), rel.lower()
    norm = f"/{rlow}"
    if low in RULE_NAMES or rlow.startswith(".cursor/rules/"):
        return "rule"
    if ext == ".sql" or low in {"schema.prisma", "schema.sql"} or "/migrations/" in norm or "/alembic/versions/" in norm:
        return "migration"
    if ext in {".md", ".mdx"}:
        return "doc"
    if low in CONFIG_NAMES:
        return "config"
    if ext in CODE_EXTS:
        return "code"
    return "doc" if rlow.startswith("docs/") else "other"


def _find_in_dirs(bin_dirs: list[Path], bin_name: str) -> str | None:
    exts = (".cmd", ".exe", "") if os.name == "nt" else ("",)
    for bdir in bin_dirs:
        for ext in exts:
            cand = bdir / f"{bin_name}{ext}"
            if cand.is_file():
                return cand.as_posix()
    return None


def _select_primary_pkg_dir(pkg_dirs: list[Path], root: Path) -> Path:
    if not pkg_dirs or root in pkg_dirs:
        return root
    return sorted(pkg_dirs, key=lambda p: (0 if (p / "node_modules").is_dir() else 1, len(p.relative_to(root).parts), p.as_posix().lower()))[0]


def _sys_install_cmds(missing_ids: set[str], has_pkg_dirs: bool, is_win: bool, is_mac: bool) -> list[str]:
    table = [
        ("gitleaks", "Gitleaks.Gitleaks" if is_win else "gitleaks", True),
        ("lychee", "lycheeverse.lychee" if is_win else "lychee", True),
        ("lefthook", "EvilMartians.Lefthook" if is_win else "lefthook", not has_pkg_dirs),
    ]
    pkgs = [pkg for tid, pkg, cond in table if tid in missing_ids and cond]
    if not pkgs:
        return []
    if is_win:
        return [f"winget install --id {p} -e --accept-source-agreements --accept-package-agreements" for p in pkgs]
    return [f"brew install {' '.join(pkgs)}"] if is_mac else []


def _build_auto_install_commands(missing_ids: set[str], pkg_dirs: list[Path], root: Path) -> list[str]:
    sys_name = platform.system().lower()
    is_win, is_mac = sys_name.startswith("win"), sys_name == "darwin"
    cmds = _sys_install_cmds(missing_ids, bool(pkg_dirs), is_win, is_mac)
    npm_needed = [pkg for tid, pkg in NPM_TOOL_PACKAGES.items() if tid in missing_ids]
    if npm_needed:
        tdir = _select_primary_pkg_dir(pkg_dirs, root)
        prefix = f"--prefix {tdir.relative_to(root).as_posix()} " if tdir != root else ""
        cmds.append(f"npm {prefix}install -D {' '.join(npm_needed)}")
    py_needed = [t for t in ("ruff", "complexipy", "tach") if t in missing_ids]
    if py_needed:
        cmds.extend([f"uv tool install {t}" for t in py_needed] if shutil.which("uv") else [f"python -m pip install {' '.join(py_needed)}"])
    if "cargo-modules" in missing_ids:
        cmds.append("cargo binstall -y cargo-modules" if shutil.which("cargo-binstall") else "cargo install cargo-modules --locked")
    if "golangci-lint" in missing_ids:
        cmds.append("winget install GolangCI.golangci-lint" if is_win else "brew install golangci-lint")
    return cmds


def _locate_tool_binary(bins: tuple[str, ...], root: Path, user_bins: list[Path], node_bins: list[Path]) -> tuple[str | None, str | None]:
    for b in bins:
        if shutil.which(b):
            return b, "PATH"
    for b in bins:
        uhit = _find_in_dirs(user_bins, b)
        if uhit:
            return uhit, "user-bin"
    for b in bins:
        lhit = _find_in_dirs(node_bins, b)
        if lhit:
            rel = Path(lhit).relative_to(root).as_posix() if Path(lhit).is_relative_to(root) else lhit
            return rel, "node_modules/.bin"
    return None, None


def probe_oss_tools(root: Path, pkg_dirs: list[Path], found_cfgs: list[str], stacks: list[str], py_tach_req: bool) -> dict[str, Any]:
    ordered_pkgs = sorted(pkg_dirs, key=lambda p: (0 if p == root else 1, len(p.relative_to(root).parts), p.as_posix()))
    node_bins = [d / "node_modules" / ".bin" for d in ordered_pkgs if (d / "node_modules" / ".bin").is_dir()]
    winget_dir = Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft" / "WinGet" / "Links" if os.name == "nt" else Path("/nonexistent")
    user_bins = [p for p in (Path.home() / ".cargo" / "bin", Path.home() / ".local" / "bin", winget_dir) if p.is_dir()]

    stack_set = set(stacks)
    installed, missing_req, missing_opt = [], [], []
    for label, bins, req_stacks, purpose in OSS_TOOLS:
        in_stack = req_stacks == "ALL" or bool(stack_set & set(req_stacks))
        if not in_stack:
            continue
        is_req = in_stack and not (label == "tach" and not py_tach_req)
        hit, source = _locate_tool_binary(bins, root, user_bins, node_bins)
        entry = {"tool": label, "bin": hit, "source": source, "required": is_req, "purpose": purpose}
        (installed if hit else (missing_req if is_req else missing_opt)).append(entry)

    return {
        "installed": installed,
        "missing_required": missing_req,
        "missing_optional": missing_opt,
        "auto_install_commands": _build_auto_install_commands({x["tool"] for x in missing_req}, ordered_pkgs, root),
        "repo_guardrail_configs": sorted(found_cfgs),
    }


def _git_cmd(root: Path, args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["git", "-c", "core.quotepath=false", *args], cwd=root, capture_output=True, text=True, encoding="utf-8", errors="replace")


def _resolve_git_path(root: Path, sub: str) -> Path:
    out = _git_cmd(root, ["rev-parse", "--git-path", sub]).stdout.strip()
    return Path(out) if Path(out).is_absolute() else (root / out)


def _tally_porcelain(root: Path, porcelain: str, window_sec: int) -> tuple[int, int, int, int, int]:
    staged = unstaged = untracked = partial = recent = 0
    now = time.time()
    for line in porcelain.splitlines():
        if len(line) < 4:
            continue
        xy, raw_p = line[:2], line[3:].strip().strip('"')
        raw_p = raw_p.split(" -> ", 1)[1].strip('"') if " -> " in raw_p else raw_p
        if xy == "??":
            untracked += 1
        else:
            staged += int(xy[0] != " ")
            unstaged += int(xy[1] != " ")
            partial += int(xy[0] != " " and xy[1] != " ")
        fp = root / raw_p
        if fp.is_file() and (now - fp.stat().st_mtime) <= window_sec:
            recent += 1
    return staged, unstaged, untracked, partial, recent


def probe_git_worktree(root: Path, window_sec: int = 600) -> dict[str, Any]:
    res = _git_cmd(root, ["rev-parse", "--is-inside-work-tree"])
    if res.returncode != 0 or res.stdout.strip() != "true":
        return {"is_git": False}

    branch = _git_cmd(root, ["rev-parse", "--abbrev-ref", "HEAD"]).stdout.strip()
    head = _git_cmd(root, ["rev-parse", "--short", "HEAD"]).stdout.strip()
    has_lock = _resolve_git_path(root, "index.lock").exists()
    hook_p = _resolve_git_path(root, "hooks/pre-commit")
    has_hook = hook_p.is_file()
    htxt = hook_p.read_text(encoding="utf-8", errors="ignore").lower() if has_hook else ""
    hook_valid = any(tok in htxt for tok in ("lefthook", "run_guardrails", "pre_commit_gate"))

    staged, unstaged, untracked, partial, recent = _tally_porcelain(root, _git_cmd(root, ["status", "--porcelain=v1", "-uall"]).stdout, window_sec)
    alerts: list[str] = []
    if has_lock:
        alerts.append("ACTIVE `.git/index.lock` detected — another Git process/session is mutating this worktree NOW!")
    if recent:
        alerts.append(f"{recent} dirty file(s) modified in last 10m (possible concurrent session — verify before editing!)")
    if partial:
        alerts.append(f"{partial} partially-staged (`MM`/`RM`) file(s) — working tree differs from staged index!")

    return {
        "is_git": True, "branch": branch, "head": head,
        "has_index_lock": has_lock, "has_pre_commit_hook": has_hook, "pre_commit_hook_valid": hook_valid,
        "staged": staged, "unstaged_tracked": unstaged, "untracked": untracked, "partially_staged": partial,
        "recent_dirty_10m_count": recent, "alerts": alerts,
    }


def _iter_repo_files(root: Path):
    for cur_dir, dirnames, filenames in os.walk(root, topdown=True, followlinks=False):
        cur_p = Path(cur_dir)
        kept = [d for d in dirnames if d not in PRUNE_DIRS and not is_reparse_or_link(cur_p / d)]
        dirnames[:] = sorted(kept, key=lambda d: (1 if d.lower() in DEPRIORITIZED_ASSET_DIRS else 0, d.lower()))
        ordered = sorted(filenames, key=lambda f: (0 if (f.lower() in CONFIG_NAMES or f.lower() in RULE_NAMES) else 1, f.lower()))
        for fname in ordered:
            fp = cur_p / fname
            if not is_reparse_or_link(fp):
                yield fp, fname, fp.relative_to(root).as_posix()


def _validate_lefthook_delegation(root: Path, lh_files: list[str], stacks: set[str]) -> list[str]:
    if not lh_files:
        return ["Missing `lefthook.yml` delegating `pre-commit` / `pre-push` to immutable `run_guardrails.py`."]
    lh_txt = "\n".join((root / r).read_text(encoding="utf-8", errors="ignore") for r in lh_files)
    errs: list[str] = []
    if "run_guardrails.py" not in lh_txt:
        errs.append("`lefthook.yml` does NOT delegate to `run_guardrails.py` (in-repo ad-hoc linter commands allow scope-narrowing bypasses!).")
    if "Rust" in stacks and ("pre-push:" not in lh_txt or "--staged" in lh_txt.split("pre-push:", 1)[-1]):
        errs.append("`lefthook.yml` lacks a full `pre-push` `run_guardrails.py` gate (required for Rust compiler-semantic 3-tier DAG verification).")
    return errs


def _has_valid_sgconfig(root: Path, sg_files: list[str]) -> bool:
    for r in sg_files:
        t = (root / r).read_text(encoding="utf-8", errors="ignore")
        dirs = [d.strip("'\"") for d in re.findall(r"-\s*([^\s#]+)", t) if not d.startswith("$")]
        if "ruleDirs" in t and dirs and all(((root / r).parent / d).is_dir() for d in dirs):
            return True
    return False


def _check_project_topology_files(root: Path, by_name: dict[str, list[str]], stacks: set[str], py_tach_req: bool) -> list[str]:
    blockers = _validate_lefthook_delegation(root, by_name.get("lefthook.yml", []), stacks)
    lsl_files = by_name.get(".ls-lint.yml", [])
    if not any("regex:" in (root / r).read_text(encoding="utf-8", errors="ignore") for r in lsl_files):
        blockers.append("Missing or weak `.ls-lint.yml` (must lock top-level source directories with `regex:^...$`).")
    if not _has_valid_sgconfig(root, by_name.get("sgconfig.yml", [])):
        blockers.append("Missing or invalid `sgconfig.yml` (`ruleDirs` must point to an existing `rules/ast-grep` directory).")
    if "Node/JS/TS" in stacks:
        knip_files = by_name.get("knip.json", []) + by_name.get("knip.jsonc", [])
        if not any(any(k in (root / r).read_text(encoding="utf-8", errors="ignore") for k in ('"entry"', '"project"', '"workspaces"')) for r in knip_files):
            blockers.append("Missing or hollow `knip.json` (must declare frontend `entry` / `project` or `workspaces`).")
    if "Python" in stacks and py_tach_req and not by_name.get("tach.toml"):
        blockers.append("Missing `tach.toml` for multi-module Python package DAG enforcement.")
    return blockers


def evaluate_readiness_blockers(root: Path, rep: dict[str, Any], py_tach_req: bool, run_canaries: bool = False) -> list[str]:
    blockers: list[str] = []
    gw, og = rep.get("git_worktree", {}), rep["oss_guardrails"]
    stacks = set(rep["detected_stacks"])
    by_name: dict[str, list[str]] = defaultdict(list)
    for rel in og["repo_guardrail_configs"]:
        by_name[Path(rel).name.lower()].append(rel)

    if gw.get("has_index_lock"):
        blockers.append("Active `.git/index.lock` present — concurrent Git mutation in progress.")
    for item in og["missing_required"]:
        blockers.append(f"Missing required OSS guardrail CLI: `{item['tool']}` ({item['purpose']}).")

    blockers.extend(_check_project_topology_files(root, by_name, stacks, py_tach_req))

    if gw.get("is_git") and not gw.get("has_pre_commit_hook"):
        blockers.append("Git `.git/hooks/pre-commit` is NOT installed — run `npx lefthook install` (or `lefthook install`).")
    elif gw.get("is_git") and not gw.get("pre_commit_hook_valid"):
        blockers.append("Git `.git/hooks/pre-commit` is empty or fake (`exit 0` bypass blocked).")

    if run_canaries and not og["missing_required"]:
        targets = rg_mod.discover_workspace_targets(root)
        blockers.extend(rg_mod.run_canary_probes(root, targets))
    return blockers


def _record_inv_file(inv: dict[str, Any], fp: Path, fname: str, rel: str) -> None:
    low = fname.lower()
    if low in REPO_GUARDRAIL_FILES:
        inv["guardrail_cfgs"].append(rel)
    if low in {"package.json", "pyproject.toml", "requirements.txt", "cargo.toml", "go.mod"}:
        inv["manifests"].add(low)
    if low == "package.json" and fp.parent not in inv["pkg_dirs"]:
        inv["pkg_dirs"].append(fp.parent)
    inv["py_inits"] += int(low == "__init__.py" and "/tests/" not in f"/{rel.lower()}")
    ext = fp.suffix.lower()
    role = classify_file(rel, fname, ext)
    inv["role_counts"][role] += 1
    if ext:
        inv["ext_counts"][ext] += 1
    if len(inv["by_role"][role]) < 30:
        inv["by_role"][role].append(rel)
    if low == "agents.md":
        if "/" in rel:
            inv["nested_agents"].append(rel)
        try:
            inv["has_ew"] = inv["has_ew"] or ("<!-- engineering-workflow:start -->" in fp.read_text(encoding="utf-8", errors="ignore")[:8192])
        except OSError:
            pass


def _collect_inventory(root: Path, max_files: int) -> dict[str, Any]:
    inv: dict[str, Any] = {
        "total": 0, "truncated": False, "skipped_secrets": 0, "has_ew": False,
        "role_counts": Counter(), "ext_counts": Counter(), "by_role": defaultdict(list),
        "nested_agents": [], "guardrail_cfgs": [], "pkg_dirs": [root] if (root / "package.json").is_file() else [],
        "manifests": set(), "py_inits": 0,
    }
    for fp, fname, rel in _iter_repo_files(root):
        if inv["total"] >= max_files:
            inv["truncated"] = True
            break
        inv["has_ew"] = inv["has_ew"] or (fname.lower() == "engineering-manifest.json")
        if is_secret_file(fname):
            inv["skipped_secrets"] += 1
            continue
        inv["total"] += 1
        _record_inv_file(inv, fp, fname, rel)
    return inv


def scan_repository(root: Path, max_files: int = 15000, verify_canaries: bool = False) -> dict[str, Any]:
    root = root.resolve()
    inv = _collect_inventory(root, max_files)
    ext_counts, manifests = inv["ext_counts"], inv["manifests"]
    stacks = [
        name for name, matched in (
            ("Node/JS/TS", "package.json" in manifests or any(ext_counts[e] for e in JS_TS_EXTS)),
            ("Python", bool(manifests & {"pyproject.toml", "requirements.txt"}) or bool(ext_counts[".py"])),
            ("Rust", "cargo.toml" in manifests or bool(ext_counts[".rs"])),
            ("Go", "go.mod" in manifests or bool(ext_counts[".go"])),
        ) if matched
    ]
    py_tach_req = inv["py_inits"] >= 2 and ext_counts[".py"] >= 5
    oss = probe_oss_tools(root, inv["pkg_dirs"], inv["guardrail_cfgs"], stacks, py_tach_req)
    rep: dict[str, Any] = {
        "root": str(root), "total_scanned_files": inv["total"], "scan_truncated": inv["truncated"],
        "skipped_secret_files": inv["skipped_secrets"], "detected_stacks": stacks,
        "python_package_dag_required": py_tach_req,
        "has_vision_md": (root / "docs" / "vision.md").is_file() or (root / "vision.md").is_file(),
        "has_project_charter": (root / "docs" / "project-charter.md").is_file(),
        "has_progress_md": (root / "docs" / "progress.md").is_file(),
        "has_root_agents_md": any((root / n).is_file() for n in ("AGENTS.md", "GEMINI.md", "CLAUDE.md")),
        "nested_agents_md": sorted(inv["nested_agents"]),
        "engineering_workflow_bound": inv["has_ew"],
        "role_counts": dict(inv["role_counts"]),
        "top_extensions": dict(ext_counts.most_common(12)),
        "key_files": dict(inv["by_role"]),
        "git_worktree": probe_git_worktree(root),
        "oss_guardrails": oss,
    }
    blockers = evaluate_readiness_blockers(root, rep, py_tach_req, run_canaries=verify_canaries)
    rep["readiness_blockers"] = blockers
    rep["guardrails_ready"] = len(blockers) == 0
    return rep


def _format_git_line(gw: dict[str, Any]) -> str:
    if not gw.get("is_git"):
        return "- **Git Worktree**: `Not initialized`"
    dirty = f"staged={gw['staged']}, unstaged={gw['unstaged_tracked']}, untracked={gw['untracked']}"
    state = "CLEAN" if (gw["staged"] + gw["unstaged_tracked"] + gw["untracked"]) == 0 else dirty
    hook = "Installed & Verified" if (gw["has_pre_commit_hook"] and gw["pre_commit_hook_valid"]) else "MISSING / INVALID (BLOCKER)"
    return f"- **Git Worktree**: `{gw['branch']}@{gw['head']}` — `{state}` | **Pre-Commit Hook**: `{hook}`"


def format_markdown(rep: dict[str, Any]) -> str:
    og, gw = rep["oss_guardrails"], rep["git_worktree"]
    verdict = "**READY (PASS — Control-Plane & Canaries Verified)**" if rep["guardrails_ready"] else "**NOT READY — BLOCKED**"
    installed_str = ", ".join(f"`{x['tool']}`" for x in og["installed"]) or "None"
    missing_str = ", ".join(f"**`{x['tool']}`**" for x in og["missing_required"]) or "None"
    lines = [
        f"# Repository Context & Control-Plane Readiness: `{Path(rep['root']).name}`",
        "",
        f"- **Guardrail Readiness**: {verdict}",
        f"- **Scanned**: `{rep['total_scanned_files']}` | **Stacks**: {', '.join(rep['detected_stacks']) or 'Greenfield'} | **Excluded Secrets**: `{rep['skipped_secret_files']}`",
        _format_git_line(gw),
        f"- **SSOT Health**: `vision.md`={'OK' if rep['has_vision_md'] else 'MISSING'} | `progress.md`={'OK' if rep['has_progress_md'] else 'MISSING'} | `AGENTS.md`={'OK' if rep['has_root_agents_md'] else 'MISSING'} | **Nested `AGENTS.md`**: {', '.join(f'`{p}`' for p in rep['nested_agents_md']) or 'None'}",
        f"- **`engineering-manifest.json` Bound**: `{'YES' if rep['engineering_workflow_bound'] else 'No'}`",
        f"- **OSS Tools Ready**: {installed_str}",
        f"- **Required OSS Tools Missing**: {missing_str}",
        "",
    ]
    for alert in gw.get("alerts", ()):
        lines.append(f"- [WORKTREE ALERT] {alert}")
    if rep["readiness_blockers"]:
        lines.append("\n## [ACTION REQUIRED] Readiness Blockers (Fix Until `--verify-ready` Exits 0)")
        lines.extend(f"- [BLOCKER] {b}" for b in rep["readiness_blockers"])
        if og["auto_install_commands"]:
            lines.extend(["", "```bash", *og["auto_install_commands"], "```"])
    return "\n".join(lines).rstrip()


def main() -> int:
    parser = argparse.ArgumentParser(description="First-principles repo context & live canary readiness gate (v2.0).")
    parser.add_argument("--root", default=".", help="Repository root")
    parser.add_argument("--max-files", type=int, default=15000)
    parser.add_argument("--verify-ready", action="store_true", help="Verify OSS binaries, control-plane `lefthook.yml`, topology manifests, and live canary probes")
    parser.add_argument("--format", choices=("md", "json"), default="md")
    args = parser.parse_args()
    rep = scan_repository(Path(args.root), max_files=args.max_files, verify_canaries=args.verify_ready)
    print(json.dumps(rep, ensure_ascii=False, indent=2) if args.format == "json" else format_markdown(rep))
    return 1 if (args.verify_ready and not rep["guardrails_ready"]) else 0


if __name__ == "__main__":
    raise SystemExit(main())
