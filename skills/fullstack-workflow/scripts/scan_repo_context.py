#!/usr/bin/env python3
"""Zero-dependency repository context, worktree safety & OSS guardrail readiness gate (<0.4s, stdlib-only).

1. Detects tech stacks (root + nested subdirs, immune to static-asset folder alphabetical truncation),
   governance/SSOT docs (`AGENTS.md`, nested `**/AGENTS.md`, `docs/vision.md`, `docs/project-charter.md`,
   `docs/progress.md`), and `engineering-manifest.json`.
2. Checks Git worktree hygiene (`-c core.quotepath=false`), `.git/index.lock`, partial staging (`MM`/`RM`),
   verified `.git/hooks/pre-commit` content, and recent (<10m) dirty-file timestamps.
3. Probes required OSS guardrail CLIs across `PATH`, `~/.cargo/bin`, `~/.local/bin`, WinGet Links, AND
   all workspace `node_modules/.bin` directories.
4. `--verify-ready` hard gate: exits `1` if ANY required OSS CLI or guardrail config for the detected stacks
   is missing, empty/hollowed-out (content fingerprint check against `off`/`warn` downgrades or `exit 0` fake hooks),
   or if Git pre-commit hooks are not installed.
"""
from __future__ import annotations

import argparse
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
    "lefthook.yml", ".pre-commit-config.yaml", "biome.json", "biome.jsonc", ".oxlintrc.json",
    "ruff.toml", "clippy.toml", ".jscpd.json", "sgconfig.yml", "knip.json", "knip.jsonc",
    ".ls-lint.yml", ".dependency-cruiser.cjs", ".dependency-cruiser.js", "tach.toml",
    "lychee.toml", ".golangci.yml", ".golangci.yaml", "atlas.hcl",
}
REPO_GUARDRAIL_FILES = {
    "lefthook.yml", ".pre-commit-config.yaml", "biome.json", "biome.jsonc", ".oxlintrc.json",
    "ruff.toml", "pyproject.toml", "clippy.toml", ".jscpd.json", "sgconfig.yml",
    "knip.json", "knip.jsonc", ".ls-lint.yml", ".dependency-cruiser.cjs",
    ".dependency-cruiser.js", "tach.toml", "lychee.toml", ".golangci.yml", ".golangci.yaml",
    "eslint.config.js", "eslint.config.mjs", "atlas.hcl",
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
    ("lefthook", ("lefthook",), "ALL", "Staged-file Git hook runner (`{staged_files}` whole-file hard gate)"),
    ("gitleaks", ("gitleaks", "secretlint"), "ALL", "Hard secret/credential scanner (`gitleaks` or `secretlint`)"),
    ("ls-lint", ("ls-lint",), "ALL", "Symmetric top-level directory & filename whitelist gate"),
    ("jscpd", ("jscpd",), "ALL", "150+ lang token-normalized whole-repo duplicate code detector"),
    ("ast-grep", ("ast-grep", "sg"), "ALL", "Whole-repo AST negative-scope architecture rules"),
    ("lychee", ("lychee",), "ALL", "Offline Markdown & `AGENTS.md` / SSOT link & anchor verifier"),
    ("biome", ("biome",), {"Node/JS/TS"}, "TS/JS cognitive complexity (<=20 / JSX <=30) & `noBarrelFile` hard gate"),
    ("oxlint", ("oxlint",), {"Node/JS/TS"}, "TS/JS control-flow nesting (`max-depth <= 4`) & React hook gate"),
    ("knip", ("knip",), {"Node/JS/TS"}, "TS/JS dead files, dead exports & 0-caller shell gate"),
    ("depcruise", ("depcruise",), {"Node/JS/TS"}, "TS/JS feature boundary & acyclic DAG (`no-circular`) gate"),
    ("clippy", ("cargo-clippy", "cargo"), {"Rust"}, "Rust `-F dead_code`, `excessive_nesting <= 6` & `cognitive_complexity <= 30`"),
    ("cargo-modules", ("cargo-modules",), {"Rust"}, "Rust compiler-semantic module dependency graph exporter"),
    ("ruff", ("ruff",), {"Python"}, "Python `F401/F841 --ignore-noqa` & `PLR1702` (`preview = true`) nesting gate"),
    ("complexipy", ("complexipy",), {"Python"}, "Python Rust-native cognitive complexity (<=20) gate"),
    ("tach", ("tach",), {"Python"}, "Python package boundary & acyclic DAG checker (multi-module Python packages)"),
    ("golangci-lint", ("golangci-lint",), {"Go"}, "Go `gocognit`, `nestif` & `nolintlint` hard gate"),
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

    def _rank(p: Path) -> tuple[int, int, str]:
        has_nm = 0 if (p / "node_modules").is_dir() else 1
        return (has_nm, len(p.relative_to(root).parts), p.relative_to(root).as_posix().lower())

    return sorted(pkg_dirs, key=_rank)[0]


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


def probe_oss_tools(
    root: Path,
    pkg_dirs: list[Path],
    found_guardrail_configs: list[str],
    detected_stacks: list[str],
    py_tach_required: bool,
) -> dict[str, Any]:
    ordered_pkgs = sorted(pkg_dirs, key=lambda p: (0 if p == root else 1, len(p.relative_to(root).parts), p.as_posix()))
    node_bins = [d / "node_modules" / ".bin" for d in ordered_pkgs if (d / "node_modules" / ".bin").is_dir()]
    winget_dir = Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft" / "WinGet" / "Links" if os.name == "nt" else Path("/nonexistent")
    user_bins = [p for p in (Path.home() / ".cargo" / "bin", Path.home() / ".local" / "bin", winget_dir) if p.is_dir()]

    stack_set = set(detected_stacks)
    installed, missing_required, missing_optional = [], [], []
    for label, bins, req_stacks, purpose in OSS_TOOLS:
        in_stack = req_stacks == "ALL" or bool(stack_set & set(req_stacks))
        if not in_stack:
            continue
        is_required = in_stack and not (label == "tach" and not py_tach_required)
        hit, source = _locate_tool_binary(bins, root, user_bins, node_bins)
        entry = {"tool": label, "bin": hit, "source": source, "required": is_required, "purpose": purpose}
        target_list = installed if hit else (missing_required if is_required else missing_optional)
        target_list.append(entry)

    missing_ids = {x["tool"] for x in missing_required}
    return {
        "installed": installed,
        "missing_required": missing_required,
        "missing_optional": missing_optional,
        "auto_install_commands": _build_auto_install_commands(missing_ids, ordered_pkgs, root),
        "bootstrap_runners": [r for r in ("npx", "uv", "uvx", "winget", "cargo") if shutil.which(r)],
        "repo_guardrail_configs": sorted(found_guardrail_configs),
    }


def _git_cmd(root: Path, args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-c", "core.quotepath=false", *args],
        cwd=root, capture_output=True, text=True, encoding="utf-8", errors="replace",
    )


def _resolve_git_path(root: Path, git_subpath: str) -> Path:
    out = _git_cmd(root, ["rev-parse", "--git-path", git_subpath]).stdout.strip()
    return Path(out) if Path(out).is_absolute() else (root / out)


def _tally_porcelain_status(root: Path, porcelain: str, recent_window_sec: int) -> tuple[int, int, int, int, int]:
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
        if fp.is_file() and (now - fp.stat().st_mtime) <= recent_window_sec:
            recent += 1
    return staged, unstaged, untracked, partial, recent


def probe_git_worktree(root: Path, recent_window_sec: int = 600) -> dict[str, Any]:
    res = _git_cmd(root, ["rev-parse", "--is-inside-work-tree"])
    if res.returncode != 0 or res.stdout.strip() != "true":
        return {"is_git": False}

    branch = _git_cmd(root, ["rev-parse", "--abbrev-ref", "HEAD"]).stdout.strip()
    head = _git_cmd(root, ["rev-parse", "--short", "HEAD"]).stdout.strip()
    has_index_lock = _resolve_git_path(root, "index.lock").exists()
    hook_path = _resolve_git_path(root, "hooks/pre-commit")
    has_hook = hook_path.is_file()
    htxt = hook_path.read_text(encoding="utf-8", errors="ignore").lower() if has_hook else ""
    hook_valid = any(tok in htxt for tok in ("lefthook", "pre-commit", "pre_commit_gate"))

    porcelain = _git_cmd(root, ["status", "--porcelain=v1", "-uall"]).stdout
    staged, unstaged, untracked, partial, recent = _tally_porcelain_status(root, porcelain, recent_window_sec)
    alerts: list[str] = []
    if has_index_lock:
        alerts.append("ACTIVE `.git/index.lock` detected — another Git process/session is mutating this worktree NOW!")
    if recent:
        alerts.append(f"{recent} dirty file(s) modified in last 10m (possible concurrent `/goal` or sibling session — verify before editing!)")
    if partial:
        alerts.append(f"{partial} partially-staged (`MM`/`RM`) file(s) — working tree differs from staged index!")

    return {
        "is_git": True, "branch": branch, "head": head,
        "has_index_lock": has_index_lock, "has_pre_commit_hook": has_hook, "pre_commit_hook_valid": hook_valid,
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


def _check_lefthook_cfg(texts: list[tuple[str, str]], stacks: set[str]) -> str | None:
    if not any(("pre_commit_gate" in t or "pre-commit" in t) and ("commands:" in t or "repos:" in t) for _, t in texts):
        return "`lefthook.yml` / `.pre-commit-config.yaml` lacks active `pre-commit` commands or `pre_commit_gate.py`."
    if "lefthook.yml" not in {Path(r).name.lower() for r, _ in texts}:
        return None
    joined = "\n".join(t for _, t in texts)
    if "Rust" in stacks and "clippy" not in joined:
        return "`lefthook.yml` is missing a `cargo clippy ... -F dead_code` command for detected Rust stack."
    if "Node/JS/TS" in stacks and not all(k in joined for k in ("biome", "oxlint", "knip", "depcruise")):
        return "`lefthook.yml` is missing one or more required JS/TS gates (`biome`, `oxlint`, `knip`, `depcruise`)."
    return None


def _check_sgconfig_cfg(root: Path, texts: list[tuple[str, str]]) -> str | None:
    for rel, t in texts:
        dirs = [d.strip("'\"") for d in re.findall(r"-\s*([^\s#]+)", t) if not d.startswith("$")]
        if "ruleDirs" in t and dirs and all(((root / rel).parent / d).is_dir() for d in dirs):
            return None
    return "`sgconfig.yml` lacks `ruleDirs` or points to a non-existent rules directory (`ast-grep` will fail or run 0 rules)."


def _check_biome_cfg(texts: list[tuple[str, str]]) -> str | None:
    for _, t in texts:
        if "noExcessiveCognitiveComplexity" not in t or "noBarrelFile" not in t:
            continue
        if re.search(r'"noExcessiveCognitiveComplexity"\s*:\s*"(?:off|warn)"', t) or re.search(r'"level"\s*:\s*"(?:off|warn)"', t):
            return "`biome.json` downgrades cognitive complexity to `warn`/`off` (must be `error`)."
        caps = [int(x) for x in re.findall(r'"maxAllowedComplexity"\s*:\s*(\d+)', t)]
        if not caps or max(caps) > 35:
            return "`biome.json` `maxAllowedComplexity` missing or set > 35 (must be <=20 for `.ts`, <=30 for `.tsx`)."
        return None
    return "`biome.json` lacks `noExcessiveCognitiveComplexity` and `noBarrelFile` rules."


def _check_clippy_cfg(texts: list[tuple[str, str]]) -> str | None:
    for _, t in texts:
        n_m = re.search(r"excessive-nesting-threshold\s*=\s*(\d+)", t)
        c_m = re.search(r"cognitive-complexity-threshold\s*=\s*(\d+)", t)
        if n_m and c_m:
            if int(n_m.group(1)) > 6 or int(c_m.group(1)) > 35:
                return f"`clippy.toml` thresholds too loose (`nesting={n_m.group(1)}`, `cognitive={c_m.group(1)}`; max `6` and `30`)."
            return None
    return "`clippy.toml` lacks `excessive-nesting-threshold` or `cognitive-complexity-threshold`."


SIMPLE_CFG_SUBSTRINGS: dict[str, tuple[tuple[str, ...], str]] = {
    ".ls-lint.yml": (("ls:",), "`.ls-lint.yml` lacks `ls:` directory rules."),
    ".jscpd.json": (('"threshold"', '"minLines"'), "`.jscpd.json` lacks clone `threshold` / `minLines` settings."),
    "knip.json": (('"entry"', '"project"', '"workspaces"'), "`knip.json` lacks `entry` / `project` / `workspaces` configuration."),
    ".dependency-cruiser.cjs": (("no-circular",), "`.dependency-cruiser.cjs` lacks `no-circular` forbidden rule."),
    "tach.toml": (("modules", "interfaces"), "`tach.toml` lacks module boundary definitions."),
    ".golangci.yml": (("gocognit", "nestif"), "`.golangci.yml` lacks `gocognit` / `nestif` complexity linters."),
}


def _read_nonempty_cfg_texts(root: Path, rel_paths: list[str]) -> list[tuple[str, str]]:
    out: list[tuple[str, str]] = []
    for rel in rel_paths:
        fp = root / rel
        txt = fp.read_text(encoding="utf-8", errors="ignore").strip() if fp.is_file() else ""
        if len(txt) >= 10:
            out.append((rel, txt))
    return out


def _check_oxlint_or_ruff_cfg(kind: str, texts: list[tuple[str, str]]) -> str | None:
    if kind == ".oxlintrc.json":
        ok = any("max-depth" in t and not re.search(r'"[^"]*max-depth"\s*:\s*"(?:off|warn)"', t) for _, t in texts)
        return None if ok else "`.oxlintrc.json` lacks active `eslint/max-depth` error rule."
    ok = any("PLR1702" in t and re.search(r"preview\s*=\s*true", t, re.I) for _, t in texts)
    return None if ok else "Python Ruff config lacks `PLR1702` + `preview = true` (`PLR1702` is inactive without `preview = true`!)."


def _validate_guardrail_config_content(root: Path, rel_paths: list[str], kind: str, stacks: set[str]) -> str | None:
    texts = _read_nonempty_cfg_texts(root, rel_paths)
    if not texts:
        return f"Guardrail config for `{kind}` is empty (0-byte shell)."
    if kind in SIMPLE_CFG_SUBSTRINGS:
        tokens, err = SIMPLE_CFG_SUBSTRINGS[kind]
        return None if any(any(tok in t for tok in tokens) for _, t in texts) else err
    dispatch = {
        "lefthook.yml": lambda: _check_lefthook_cfg(texts, stacks),
        "sgconfig.yml": lambda: _check_sgconfig_cfg(root, texts),
        "biome.json": lambda: _check_biome_cfg(texts),
        "clippy.toml": lambda: _check_clippy_cfg(texts),
        ".oxlintrc.json": lambda: _check_oxlint_or_ruff_cfg(kind, texts),
        "ruff.toml": lambda: _check_oxlint_or_ruff_cfg(kind, texts),
    }
    fn = dispatch.get(kind)
    return fn() if fn else None


def _required_configs_for_stacks(stacks: set[str], py_tach_required: bool) -> list[tuple[str, set[str], str]]:
    req: list[tuple[str, set[str], str]] = [
        ("lefthook.yml", {"lefthook.yml", ".pre-commit-config.yaml"}, "Staged hook runner config"),
        (".ls-lint.yml", {".ls-lint.yml"}, "Symmetric top-level directory whitelist config"),
        (".jscpd.json", {".jscpd.json"}, "Whole-repo clone detection config"),
        ("sgconfig.yml", {"sgconfig.yml"}, "Whole-repo AST negative-scope config"),
    ]
    if "Node/JS/TS" in stacks:
        req.extend([
            ("biome.json", {"biome.json", "biome.jsonc"}, "Biome cognitive complexity & `noBarrelFile` config"),
            (".oxlintrc.json", {".oxlintrc.json"}, "Oxlint `max-depth <= 4` control-flow nesting config"),
            ("knip.json", {"knip.json", "knip.jsonc"}, "Knip dead-export & 0-caller config"),
            (".dependency-cruiser.cjs", {".dependency-cruiser.cjs", ".dependency-cruiser.js"}, "Frontend DAG & feature-isolation config"),
        ])
    if "Rust" in stacks:
        req.append(("clippy.toml", {"clippy.toml"}, "Rust `excessive-nesting-threshold` & `cognitive-complexity-threshold` config"))
    if "Python" in stacks:
        req.append(("ruff.toml", {"ruff.toml", "pyproject.toml"}, "Python Ruff `PLR1702` (`preview = true`) nesting & lint config"))
        if py_tach_required:
            req.append(("tach.toml", {"tach.toml"}, "Python multi-module boundary & DAG config"))
    if "Go" in stacks:
        req.append((".golangci.yml", {".golangci.yml", ".golangci.yaml"}, "Go `gocognit` / `nestif` / `nolintlint` config"))
    return req


def evaluate_readiness_blockers(root: Path, rep: dict[str, Any], py_tach_required: bool) -> list[str]:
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

    for label, accepted, why in _required_configs_for_stacks(stacks, py_tach_required):
        matched = [r for name in accepted for r in by_name.get(name, [])]
        if not matched:
            blockers.append(f"Missing required guardrail config `{label}` ({why}).")
            continue
        err = _validate_guardrail_config_content(root, matched, label, stacks)
        if err:
            blockers.append(f"Invalid/hollow `{label}`: {err}")

    if gw.get("is_git") and not gw.get("has_pre_commit_hook"):
        blockers.append("Git `.git/hooks/pre-commit` is NOT installed — run `npx lefthook install` (or `lefthook install`).")
    elif gw.get("is_git") and not gw.get("pre_commit_hook_valid"):
        blockers.append("Git `.git/hooks/pre-commit` is empty or does not invoke `lefthook` / `pre_commit_gate.py` (fake `exit 0` hook blocked).")
    return blockers


def _inspect_agents_marker(fp: Path) -> bool:
    try:
        return "<!-- engineering-workflow:start -->" in fp.read_text(encoding="utf-8", errors="ignore")[:8192]
    except OSError:
        return False


def _record_inventory_file(inv: dict[str, Any], fp: Path, fname: str, rel: str) -> None:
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
        inv["has_ew"] = inv["has_ew"] or _inspect_agents_marker(fp)


def _collect_repo_inventory(root: Path, max_files: int) -> dict[str, Any]:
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
        _record_inventory_file(inv, fp, fname, rel)
    return inv


def scan_repository(root: Path, max_files: int = 15000) -> dict[str, Any]:
    root = root.resolve()
    inv = _collect_repo_inventory(root, max_files)
    ext_counts, manifests = inv["ext_counts"], inv["manifests"]
    js_ts_count = sum(ext_counts[e] for e in JS_TS_EXTS)
    stacks = [
        name for name, matched in (
            ("Node/JS/TS", "package.json" in manifests or bool(js_ts_count)),
            ("Python", bool(manifests & {"pyproject.toml", "requirements.txt"}) or bool(ext_counts[".py"])),
            ("Rust", "cargo.toml" in manifests or bool(ext_counts[".rs"])),
            ("Go", "go.mod" in manifests or bool(ext_counts[".go"])),
        ) if matched
    ]
    py_tach_required = inv["py_inits"] >= 2 and ext_counts[".py"] >= 5
    oss = probe_oss_tools(root, inv["pkg_dirs"], inv["guardrail_cfgs"], stacks, py_tach_required=py_tach_required)
    rep: dict[str, Any] = {
        "root": str(root),
        "total_scanned_files": inv["total"],
        "truncated": inv["truncated"],
        "detected_stacks": stacks,
        "python_package_dag_required": py_tach_required,
        "ssot_presence": {
            "vision_md": (root / "docs" / "vision.md").is_file() or (root / "vision.md").is_file(),
            "project_charter_md": (root / "docs" / "project-charter.md").is_file(),
            "progress_md": (root / "docs" / "progress.md").is_file(),
            "root_agents_md": (root / "AGENTS.md").is_file(),
            "nested_agents_md": inv["nested_agents"],
        },
        "engineering_workflow_bound": inv["has_ew"],
        "git_worktree": probe_git_worktree(root),
        "role_counts": dict(inv["role_counts"]),
        "top_extensions": dict(ext_counts.most_common(8)),
        "key_files": {k: inv["by_role"][k] for k in ("rule", "doc", "migration", "config") if inv["by_role"].get(k)},
        "excluded_secret_files_count": inv["skipped_secrets"],
        "oss_guardrails": oss,
    }
    rep["readiness_blockers"] = evaluate_readiness_blockers(root, rep, py_tach_required=py_tach_required)
    rep["guardrails_ready"] = len(rep["readiness_blockers"]) == 0
    return rep


def _format_git_lines(gw: dict[str, Any]) -> list[str]:
    if not gw.get("is_git"):
        return []
    clean = (gw["staged"] + gw["unstaged_tracked"] + gw["untracked"]) == 0
    state = "CLEAN" if clean else f"DIRTY (staged={gw['staged']}, unstaged={gw['unstaged_tracked']}, partial={gw['partially_staged']}, untracked={gw['untracked']})"
    hook = "Installed & Verified" if gw.get("pre_commit_hook_valid") else ("INVALID/HOLLOW" if gw.get("has_pre_commit_hook") else "MISSING (`npx lefthook install`)")
    out = [f"- **Git Worktree**: `{gw['branch']}@{gw['head']}` — `{state}` | **Pre-Commit Hook**: `{hook}`"]
    out.extend(f"- **[WORKTREE ALERT]**: {a}" for a in gw.get("alerts", []))
    return out


def _format_blocker_section(blockers: list[str], auto_cmds: list[str]) -> list[str]:
    if not blockers:
        return []
    out = ["## [ACTION REQUIRED] Missing or Invalid Hard Guardrails (AI Must Fix & Re-Verify Before Coding)"]
    out.extend(f"- [BLOCKER] {b}" for b in blockers)
    if auto_cmds:
        out.extend(["", "### Suggested Auto-Install Commands", "```bash", *auto_cmds, "```"])
    out.append("")
    return out


def format_markdown(rep: dict[str, Any], verify_ready: bool = False) -> str:
    og, ssot = rep["oss_guardrails"], rep["ssot_presence"]
    installed_str = ", ".join(
        f"`{x['tool']}` ({x['bin']})" if x.get("source") == "node_modules/.bin" else f"`{x['tool']}`"
        for x in og["installed"]
    ) or "None"
    missing_str = ", ".join(f"`{x['tool']}`" for x in og["missing_required"]) or "None"
    cfg_str = ", ".join(f"`{c}`" for c in og["repo_guardrail_configs"]) or "None"
    badge = "READY (PASS)" if rep["guardrails_ready"] else "NOT READY (AUTO-INSTALL REQUIRED BEFORE CODING)"
    nested = f" | **Nested `AGENTS.md`**: {', '.join(f'`{p}`' for p in ssot['nested_agents_md'])}" if ssot["nested_agents_md"] else ""

    lines = [
        f"# Repository Context & OSS Guardrail Probe: `{Path(rep['root']).name}`",
        "",
        f"- **Guardrail Readiness**: **{badge}**",
        f"- **Scanned**: `{rep['total_scanned_files']}`{' (truncated)' if rep['truncated'] else ''} | **Stacks**: {', '.join(rep['detected_stacks']) or 'None'} | **Excluded Secrets**: `{rep['excluded_secret_files_count']}`",
        *_format_git_lines(rep.get("git_worktree", {})),
        f"- **SSOT Health**: `vision.md`={'OK' if ssot['vision_md'] else 'MISSING'} | `project-charter.md`={'OK' if ssot['project_charter_md'] else 'MISSING'} | `progress.md`={'OK' if ssot['progress_md'] else 'MISSING'} | `AGENTS.md`={'OK' if ssot['root_agents_md'] else 'MISSING'}{nested}",
        f"- **`engineering-manifest.json` Bound**: `{'YES (Use 7-Rule Bridge OR 4-Step Clean Decommission)' if rep['engineering_workflow_bound'] else 'No'}`",
        f"- **Repo Guardrail Configs (Root + Nested)**: {cfg_str}",
        f"- **OSS Tools Ready**: {installed_str}",
        f"- **Required OSS Tools Missing**: {missing_str}",
        "",
        *_format_blocker_section(rep["readiness_blockers"], og["auto_install_commands"]),
    ]
    for key, title in (("rule", "Governance & Rule Files"), ("doc", "Docs & SSOT"), ("migration", "Migrations & Schema"), ("config", "Key Configs")):
        items = rep["key_files"].get(key, [])
        if items:
            lines.extend([f"## {title}", *(f"- `{p}`" for p in items[:15]), ""])
    return "\n".join(lines).rstrip()


def main() -> int:
    parser = argparse.ArgumentParser(description="Low-token repo context, worktree safety & OSS guardrail readiness gate.")
    parser.add_argument("--root", default=".", help="Repository root")
    parser.add_argument("--max-files", type=int, default=15000)
    parser.add_argument("--verify-ready", action="store_true", help="Exit 1 if any required OSS guardrail CLI, config, or Git pre-commit hook is missing/invalid")
    parser.add_argument("--format", choices=("md", "json"), default="md")
    args = parser.parse_args()
    rep = scan_repository(Path(args.root), max_files=args.max_files)
    print(json.dumps(rep, ensure_ascii=False, indent=2) if args.format == "json" else format_markdown(rep, verify_ready=args.verify_ready))
    return 1 if (args.verify_ready and not rep["guardrails_ready"]) else 0


if __name__ == "__main__":
    raise SystemExit(main())
