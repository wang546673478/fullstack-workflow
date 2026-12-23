#!/usr/bin/env python3
"""Zero-dependency AI-specific Git pre-commit hard guard (complements lefthook + OSS linters).

Enforces AI coding failure modes that standard OSS linters do NOT cover, plus hard fallback invocation
of `gitleaks` / `lychee` so AI can never bypass secret or broken-doc-link scanning:
1. Partially staged file drift (`MM`/`RM` status: tested working tree != committed staged snapshot).
2. Hard staged secret scan (`gitleaks protect --staged` or `secretlint` — BLOCKS if neither is installed!).
3. Offline Markdown & `AGENTS.md` / SSOT link verification (`lychee --offline` when docs/AGENTS are touched).
4. Zero lint-suppression gaming: blocks BOTH crate-level `#![allow(dead_code)]` AND item-level `#[allow(dead_code)]`
   in non-test Rust production code, plus newly staged `biome-ignore`, `@ts-ignore`, `@ts-expect-error`,
   `eslint-disable`, `# noqa`, and `//nolint` suppression comments in staged diffs.
5. Zero pure-forwarding shells & mechanical splits: blocks `*_part1`/`*_extra` filenames, 0-line code files,
   and non-entrypoint `.rs`/`.py` files containing ONLY `use`/`pub use`/`mod`/`from ... import` re-exports
   with zero real `fn`/`struct`/`enum`/`trait`/`impl`/`const`/`static`/`class`/`def` definitions (regardless of line count!).
6. Two-tier whole-file size guardrail (never 500-line death cap!): `<=800` lines completely free, `801..1200`
   soft warning, `>1200` hard blocker (exempting declarative migrations, locales, `.d.ts`, `tokens.css`).
7. Smart Substantive Blast-Radius Check (`git diff --cached -M85%`): exempts pure `git mv` renames and
   mechanical `import`/`use` path-sync files, counting ONLY files with substantive logic edits (`<=20` files).
8. Fake-green `skipped` test downgrades + Frozen-Tree verification (`--cmd`).
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import signal
import subprocess
from pathlib import Path
from typing import Any

FORBIDDEN_STAGED_PATTERNS = (
    (re.compile(r"(^|/)\.env($|\.(?!example$|sample$|template$).+)", re.I), "Secret `.env*` file staged"),
    (re.compile(r"(^|/)dev-docs(/|$)", re.I), "Private `dev-docs/` file staged (must stay gitignored)"),
    (re.compile(r"\.(pem|key|p12|pfx|keystore|sqlite3?-wal|sqlite3?-shm)$", re.I), "Private key or volatile DB WAL staged"),
    (re.compile(r"\.(bak|tmp|orig|rej|swp)$|~$|\.before-[^/]+\.[a-z]+$", re.I), "Temporary/backup snapshot file staged"),
)
SKIP_OUTPUT_RE = re.compile(r"\b(\d+)\s+skipped\b|\bskipped[=:]\s*([1-9]\d*)\b|\bSKIPPED\b|\b([1-9]\d*)\s+pending\b", re.I)
MECHANICAL_SPLIT_RE = re.compile(r"(?:_part\d+|_extra|_misc|_helpers?\d+|_utils?\d+)\.[a-z]+$", re.I)

# Matches BOTH `#![allow(dead_code)]` AND item-level `#[allow(dead_code)]` / `unused_imports`
RUST_ALLOW_DEAD_RE = re.compile(
    r"#!?\s*\[\s*allow\([^\]]*\b(?:dead_code|unused_imports|unused_variables|unused)\b[^\]]*\)\s*\]"
)
# Matches newly added inline linter suppression comments in `+` diff lines across TS/JS/Py/Go/Rust
INLINE_SUPPRESSION_DIFF_RE = re.compile(
    r"(?:biome-ignore\b|@ts-ignore\b|@ts-expect-error\b|eslint-disable\b|#\s*noqa\b|//\s*nolint\b|#!?\s*\[\s*allow\(\s*(?:clippy::(?:cognitive_complexity|excessive_nesting)|dead_code|unused_imports))"
)
RUST_REAL_DEF_RE = re.compile(
    r"^\s*(?:pub(?:\s*\([^)]*\))?\s+)?(?:async\s+)?(?:unsafe\s+)?(?:const\s+)?(?:fn|struct|enum|trait|impl|type|const|static|macro_rules!|union)\b",
    re.M,
)
PY_REAL_DEF_RE = re.compile(r"^\s*(?:async\s+def|def|class)\b|^\s*[A-Z_][A-Z0-9_]*\s*=", re.M)
IMPORT_ONLY_LINE_RE = re.compile(
    r"^(?:\s*|\s*//.*|\s*#.*|\s*/\*.*\*/\s*|\s*(?:pub(?:\([^)]*\))?\s+)?(?:use|mod)\s+.+|\s*import\s+.+|\s*export\s+(?:type\s+)?(?:\*|\{).+|\s*from\s+\S+\s+import\s+.+|\s*[{}(),;]+\s*)$"
)

RUST_ENTRYPOINTS = {"lib.rs", "main.rs", "mod.rs", "build.rs"}
PY_ENTRYPOINTS = {"__init__.py", "__main__.py", "conftest.py"}
CODE_EXTS = {".py", ".ts", ".tsx", ".js", ".jsx", ".rs", ".go", ".java", ".vue", ".svelte"}
DECLARATIVE_EXEMPT_SEGMENTS = {"migrations", "locales", "i18n", "generated", "__generated__", "fixtures"}

FILE_WARN_LINES = 800
FILE_HARD_CAP_LINES = 1200


def run_git(root: Path, args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, encoding="utf-8", errors="replace")


def _find_tool(root: Path, names: tuple[str, ...]) -> str | None:
    for n in names:
        hit = shutil.which(n)
        if hit:
            return hit
    extra_dirs = [
        Path.home() / ".cargo" / "bin",
        Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft" / "WinGet" / "Links" if os.name == "nt" else Path("/nonexistent"),
        root / "node_modules" / ".bin",
        root / "ui" / "app" / "node_modules" / ".bin",
        root / "frontend" / "node_modules" / ".bin",
    ]
    exts = (".exe", ".cmd", "") if os.name == "nt" else ("",)
    for d in extra_dirs:
        if not d.is_dir():
            continue
        for n in names:
            for ext in exts:
                cand = d / f"{n}{ext}"
                if cand.is_file():
                    return str(cand)
    return None


def _parse_porcelain(stdout: str) -> tuple[list[str], list[str], list[str], list[str]]:
    staged, unstaged_tracked, untracked, partially_staged = [], [], [], []
    for line in stdout.splitlines():
        if len(line) < 4:
            continue
        xy, path_str = line[:2], line[3:].strip().strip('"')
        if " -> " in path_str:
            path_str = path_str.split(" -> ", 1)[1].strip('"')
        if xy == "??":
            untracked.append(path_str)
            continue
        if xy[0] != " ":
            staged.append(path_str)
        if xy[1] != " ":
            unstaged_tracked.append(path_str)
        if xy[0] != " " and xy[1] != " ":
            partially_staged.append(path_str)
    return staged, unstaged_tracked, untracked, partially_staged


def _is_test_path(rel: str) -> bool:
    low = rel.lower().replace("\\", "/")
    return (
        "/tests/" in f"/{low}"
        or "/__tests__/" in f"/{low}"
        or low.endswith(("_tests.rs", "/tests.rs", ".test.ts", ".test.tsx", ".test.js", ".test.mjs", ".spec.ts", ".spec.tsx"))
        or Path(low).name.startswith("test_")
    )


def _is_declarative_exempt(rel: str) -> bool:
    norm = rel.lower().replace("\\", "/")
    parts = set(norm.split("/"))
    return bool(parts & DECLARATIVE_EXEMPT_SEGMENTS) or norm.endswith((".d.ts", "tokens.css", ".sql", ".json"))


def _strip_rust_cfg_test_tail(raw: str) -> str:
    m = re.search(r"^\s*#\[\s*cfg\(\s*test\s*\)\s*\]\s*(?:mod\b|\n\s*mod\b)", raw, re.M)
    return raw[: m.start()] if m else raw


def _audit_staged_file(root: Path, rel: str, ratchet: dict[str, int], blockers: list[str], warnings: list[str]) -> None:
    for pat, reason in FORBIDDEN_STAGED_PATTERNS:
        if pat.search(rel):
            blockers.append(f"{reason}: `{rel}`")
    fp = root / rel
    ext = fp.suffix.lower()
    if not (fp.is_file() and ext in CODE_EXTS):
        return
    if MECHANICAL_SPLIT_RE.search(rel):
        blockers.append(f"Mechanical line-count split filename (`*_partN`/`*_extra`): `{rel}` — split by business domain instead.")
    try:
        raw = fp.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return

    total_lines = len(raw.splitlines())
    if rel in ratchet and total_lines > ratchet[rel]:
        blockers.append(f"Legacy ratchet regression: `{rel}` is `{total_lines}`L > cap `{ratchet[rel]}`L.")

    if not _is_test_path(rel) and not _is_declarative_exempt(rel):
        if total_lines > FILE_HARD_CAP_LINES and rel not in ratchet:
            blockers.append(
                f"God-file hard cap exceeded: `{rel}` is `{total_lines}`L > `{FILE_HARD_CAP_LINES}`L. Split along cohesive domain boundaries."
            )
        elif total_lines > FILE_WARN_LINES:
            warnings.append(
                f"Large file notice: `{rel}` is `{total_lines}`L (`800..1200`L zone — fine for cohesive flat single-page forms/transactions; split only if high Git churn or mixed domains)."
            )

    non_empty = [ln.strip() for ln in raw.splitlines() if ln.strip() and not ln.strip().startswith(("//", "#", "/*", "*"))]
    fname_low = fp.name.lower()

    if len(non_empty) == 0 and fname_low != "__init__.py":
        blockers.append(f"Empty 0-line code file: `{rel}` — implement real logic or `git rm` it.")
        return

    # Semantic forwarding-shell detection (line-count agnostic!)
    if not _is_test_path(rel):
        if ext == ".rs" and fname_low not in RUST_ENTRYPOINTS:
            prod_rs = _strip_rust_cfg_test_tail(raw)
            if not RUST_REAL_DEF_RE.search(prod_rs):
                blockers.append(
                    f"Pure forwarding/re-export shell (`0` real fn/struct/enum/trait/impl/const definitions): `{rel}` — update callers directly and delete forwarding shells."
                )
            if RUST_ALLOW_DEAD_RE.search(prod_rs):
                blockers.append(
                    f"Dead-code suppression (`#[allow(dead_code)]` / `#![allow(dead_code)]`) in production file `{rel}` — use `-F dead_code`, wire a live caller, or delete unused items."
                )
        elif ext == ".py" and fname_low not in PY_ENTRYPOINTS:
            if not PY_REAL_DEF_RE.search(raw) and all(IMPORT_ONLY_LINE_RE.match(ln) for ln in raw.splitlines()):
                blockers.append(f"Pure import-forwarding shell (`0` real definitions): `{rel}` — import directly from source module.")


def _audit_staged_diff_suppressions_and_blast(
    root: Path,
    staged: list[str],
    max_substantive_batch: int,
    strict_batch: bool,
    blockers: list[str],
    warnings: list[str],
) -> tuple[int, int]:
    """Uses native `git diff --cached -M85%` to inspect added lines for inline suppressions AND
    separate substantive logic files from mechanical `git mv` / import-path-only updates."""
    if not staged:
        return 0, 0
    diff_out = run_git(root, ["diff", "--cached", "-M85%", "--unified=0"]).stdout
    cur_file: str | None = None
    changed_lines_by_file: dict[str, list[str]] = {}

    for line in diff_out.splitlines():
        if line.startswith("+++ b/"):
            cur_file = line[6:].strip().strip('"')
            changed_lines_by_file.setdefault(cur_file, [])
        elif line.startswith("+++ /dev/null"):
            cur_file = None
        elif cur_file and (line.startswith("+") or line.startswith("-")) and not line.startswith(("+++", "---")):
            body = line[1:]
            changed_lines_by_file[cur_file].append(body)
            if line.startswith("+") and Path(cur_file).suffix.lower() in CODE_EXTS and not _is_test_path(cur_file):
                if INLINE_SUPPRESSION_DIFF_RE.search(body):
                    blockers.append(
                        f"Inline linter suppression added in `{cur_file}` (`{body.strip()[:90]}`) — fix the underlying nesting/complexity/dead-code issue instead of silencing the linter."
                    )

    substantive_code_files = 0
    mechanical_code_files = 0
    for rel in staged:
        if Path(rel).suffix.lower() not in CODE_EXTS:
            continue
        lines = changed_lines_by_file.get(rel, [])
        if not lines or all(IMPORT_ONLY_LINE_RE.match(ln) for ln in lines):
            mechanical_code_files += 1
        else:
            substantive_code_files += 1

    if max_substantive_batch > 0 and substantive_code_files > max_substantive_batch:
        msg = (
            f"Substantive blast-radius exceeded (`{substantive_code_files}` logic-modified code files > `{max_substantive_batch}` single-domain cap; "
            f"`{mechanical_code_files}` pure rename/import-sync files were auto-exempted). Keep substantive logic refactors to 1 domain per compile-green commit."
        )
        (blockers if strict_batch else warnings).append(msg)
    return substantive_code_files, mechanical_code_files


def _run_hard_oss_subgates(root: Path, staged: list[str], blockers: list[str]) -> None:
    if not staged:
        return
    # 1. Mandatory Staged Secret Scan (gitleaks preferred, secretlint fallback; missing both = BLOCKER)
    gitleaks_bin = _find_tool(root, ("gitleaks",))
    secretlint_bin = _find_tool(root, ("secretlint",))
    if gitleaks_bin:
        res = subprocess.run(
            [gitleaks_bin, "protect", "--staged", "--no-banner", "--redact"],
            cwd=root, capture_output=True, text=True, encoding="utf-8", errors="replace",
        )
        if res.returncode != 0:
            tail = "\n".join((res.stdout + "\n" + res.stderr).strip().splitlines()[-10:])
            blockers.append(f"`gitleaks protect --staged` detected secret(s) (`exit={res.returncode}`): {tail}")
    elif secretlint_bin:
        existing_staged = [p for p in staged if (root / p).is_file()]
        if existing_staged:
            cmd = (["cmd", "/c", secretlint_bin] if os.name == "nt" and secretlint_bin.endswith(".cmd") else [secretlint_bin]) + existing_staged
            res = subprocess.run(cmd, cwd=root, capture_output=True, text=True, encoding="utf-8", errors="replace")
            if res.returncode != 0:
                blockers.append(f"`secretlint` detected secret(s) in staged files (`exit={res.returncode}`).")
    else:
        blockers.append(
            "Mandatory secret scanner missing: install `gitleaks` (`winget install --id Gitleaks.Gitleaks -e` / `brew install gitleaks`) before committing."
        )

    # 2. Mandatory Offline Markdown & AGENTS.md Link Check whenever any .md file or directory move is staged
    has_md_or_delete = any(p.lower().endswith(".md") for p in staged) or bool(
        run_git(root, ["diff", "--cached", "--diff-filter=DR", "--name-only"]).stdout.strip()
    )
    if has_md_or_delete:
        lychee_bin = _find_tool(root, ("lychee",))
        if not lychee_bin:
            blockers.append(
                "Mandatory offline doc-link checker `lychee` missing (`winget install --id lycheeverse.lychee -e` / `brew install lychee`) — required when modifying Markdown or moving/deleting files."
            )
        else:
            md_targets = [
                str(p.relative_to(root).as_posix())
                for p in [
                    root / "AGENTS.md",
                    root / "README.md",
                    *(root.glob("*/AGENTS.md")),
                    *(root.glob("*/*/AGENTS.md")),
                    *((root / "docs").rglob("*.md") if (root / "docs").is_dir() else []),
                ]
                if p.is_file() and not any(seg in {"node_modules", "target", ".git", "writing-skills"} for seg in p.parts)
            ]
            if md_targets:
                res = subprocess.run(
                    [lychee_bin, "--offline", "--no-progress", "--include-fragments", *sorted(set(md_targets))],
                    cwd=root, capture_output=True, text=True, encoding="utf-8", errors="replace",
                )
                if res.returncode != 0:
                    tail = "\n".join((res.stdout + "\n" + res.stderr).strip().splitlines()[-12:])
                    blockers.append(f"`lychee --offline` detected broken local Markdown links/anchors in SSOT/`AGENTS.md`:\n{tail}")


def run_test_command(root: Path, cmd: str, timeout_sec: int) -> dict[str, Any]:
    kwargs: dict[str, Any] = {
        "cwd": root, "shell": True, "stdout": subprocess.PIPE, "stderr": subprocess.STDOUT,
        "text": True, "encoding": "utf-8", "errors": "replace",
    }
    kwargs["creationflags" if os.name == "nt" else "start_new_session"] = subprocess.CREATE_NEW_PROCESS_GROUP if os.name == "nt" else True
    proc = subprocess.Popen(cmd, **kwargs)
    try:
        output, _ = proc.communicate(timeout=timeout_sec)
        exit_code, timed_out = proc.returncode, False
    except subprocess.TimeoutExpired:
        timed_out, exit_code = True, 124
        if os.name == "nt":
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], capture_output=True)
        else:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
        output, _ = proc.communicate()
    has_skips = bool(SKIP_OUTPUT_RE.search(output or ""))
    verdict = "FAIL" if (timed_out or exit_code != 0) else ("PARTIAL (SKIPPED tests detected)" if has_skips else "PASS")
    return {
        "command": cmd, "exit_code": exit_code, "timed_out": timed_out,
        "has_skipped_tests": has_skips, "verdict": verdict,
        "output_tail": "\n".join((output or "").splitlines()[-30:]),
    }


def evaluate_gate(
    root: Path,
    cmd: str | None,
    timeout_sec: int,
    ratchet_path: Path | None = None,
    max_batch: int = 20,
    strict_batch: bool = False,
) -> dict[str, Any]:
    root = root.resolve()
    if run_git(root, ["rev-parse", "--is-inside-work-tree"]).stdout.strip() != "true":
        raise SystemExit(f"ERROR: `{root}` is not inside a Git working tree.")

    rev = run_git(root, ["rev-parse", "--short", "HEAD"])
    head_sha = rev.stdout.strip() if rev.returncode == 0 and rev.stdout.strip() else "(initial-unborn-HEAD)"
    staged, unstaged_tracked, untracked, partially_staged = _parse_porcelain(run_git(root, ["status", "--porcelain=v1", "-uall"]).stdout)
    ratchet = json.loads(ratchet_path.read_text(encoding="utf-8")) if (ratchet_path and ratchet_path.is_file()) else {}
    blockers, warnings = [], []

    for rel in staged:
        _audit_staged_file(root, rel, ratchet, blockers, warnings)
    if partially_staged:
        blockers.append("Partially staged file(s) have unstaged edits: " + ", ".join(f"`{p}`" for p in partially_staged))

    substantive_count, mechanical_count = _audit_staged_diff_suppressions_and_blast(
        root, staged, max_batch, strict_batch, blockers, warnings
    )
    _run_hard_oss_subgates(root, staged, blockers)

    targets = staged or (unstaged_tracked + untracked)
    if any("migration" in p.lower() or p.endswith(("schema.prisma", "schema.sql")) for p in targets) and not any(p.startswith("docs/") or p.lower().endswith(".md") for p in targets) and (root / "docs").is_dir():
        warnings.append("Schema/migration changed without updating `docs/` (sync `docs/database-design-plan.md` + `Correction Log`).")
    if any(p.startswith("docs/stages/") for p in targets) and (root / "docs").is_dir():
        master_docs = {"docs/database-design-plan.md", "docs/backend-ssot.md", "docs/backend-architecture.md", "docs/frontend-skeleton-plan.md"}
        if not (set(targets) & master_docs):
            warnings.append("Stage SSOT modified without touching top-level skeleton SSOTs — verify if any Stage decision altered master table counts/paths/contracts (Upward SSOT Backflow).")
    if (root / "engineering-manifest.json").is_file():
        warnings.append("`engineering-manifest.json` detected: run `check_project.py --mode commit --run-checks` before handoff (or run 4-Step Clean Decommission if retiring it).")
        if unstaged_tracked:
            warnings.append(f"Unstaged tracked files present ({len(unstaged_tracked)}); `check_project.py` rejects unstaged edits.")

    test_result = None
    if cmd:
        pre = run_git(root, ["status", "--porcelain=v1"]).stdout
        test_result = run_test_command(root, cmd, timeout_sec)
        post = run_git(root, ["status", "--porcelain=v1"]).stdout
        if test_result["exit_code"] != 0:
            blockers.append(f"Verification command failed (`exit={test_result['exit_code']}`).")
        elif test_result["has_skipped_tests"]:
            blockers.append("Verification exited 0 but contains SKIPPED tests — fake-green skips are blocked.")
        if pre != post:
            blockers.append("Frozen-Tree Violation: `--cmd` mutated or created files in the working tree!")

    overall = "BLOCKED" if blockers else ("PASS_WITH_WARNINGS" if warnings else "PASS")
    return {
        "root": str(root), "head_sha": head_sha, "overall": overall,
        "staged_count": len(staged), "substantive_code_files": substantive_count, "mechanical_code_files": mechanical_count,
        "unstaged_tracked_count": len(unstaged_tracked), "untracked_count": len(untracked),
        "blockers": blockers, "warnings": warnings, "test_result": test_result,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="AI-specific Git pre-commit & frozen-tree hard guard.")
    parser.add_argument("--root", default=".", help="Git repository root")
    parser.add_argument("--cmd", help="Optional verification/test command to run")
    parser.add_argument("--timeout", type=int, default=180)
    parser.add_argument("--ratchet", help="Optional legacy file line-cap ratchet JSON")
    parser.add_argument("--max-batch", type=int, default=20, help="Substantive logic-modified code file threshold (mechanical renames/imports auto-exempted)")
    parser.add_argument("--strict-batch", action="store_true", help="Escalate --max-batch violation from warning to hard blocker")
    parser.add_argument("--format", choices=("md", "json"), default="md")
    args = parser.parse_args()

    rep = evaluate_gate(
        Path(args.root),
        args.cmd,
        args.timeout,
        Path(args.ratchet) if args.ratchet else None,
        max_batch=args.max_batch,
        strict_batch=args.strict_batch,
    )
    if args.format == "json":
        print(json.dumps(rep, ensure_ascii=False, indent=2))
    else:
        print(f"# AI Pre-Commit Guard: **{rep['overall']}** (`HEAD={rep['head_sha']}`)")
        print(
            f"- **Staged**: `{rep['staged_count']}` (Substantive Logic: `{rep['substantive_code_files']}`, Mechanical Rename/Import: `{rep['mechanical_code_files']}`) "
            f"| **Unstaged Tracked**: `{rep['unstaged_tracked_count']}` | **Untracked**: `{rep['untracked_count']}`"
        )
        for b in rep["blockers"]:
            print(f"- [BLOCKER] {b}")
        for w in rep["warnings"]:
            print(f"- [WARN] {w}")
        if rep["test_result"]:
            tr = rep["test_result"]
            print(f"\n## Verification: **{tr['verdict']}** (`exit={tr['exit_code']}`)")
            if tr["output_tail"]:
                print(f"```text\n{tr['output_tail']}\n```")
    return 1 if rep["overall"] == "BLOCKED" else 0


if __name__ == "__main__":
    raise SystemExit(main())
