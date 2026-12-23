#!/usr/bin/env python3
"""Zero-dependency AI-specific Git pre-commit guard (complements lefthook + gitleaks + OSS linters).

Focuses ONLY on AI coding failure modes that standard OSS linters/hook tools do NOT check:
1. Partially staged file drift (`MM`/`RM` status: tested working tree != committed staged snapshot).
2. Fake-green `skipped` test downgrades (`--cmd` exiting 0 with skipped/pending tests -> PARTIAL).
3. Frozen-Tree verification (`--cmd` mutating or creating tracked/untracked files during tests).
4. AI slop, dead-code masking & private-IP tells: staged `dev-docs/`, `.env*`/keys, `*_part1`/`*_extra`
   mechanical file slicing, 0-line empty code files, hollow module shells (<=4 non-empty lines in
   routes/modules/layouts/services), crate-level `#![allow(dead_code)]` masking, mega-batch blast-radius
   warnings (`--max-batch`), and optional `--ratchet` JSON caps so legacy oversized files never regress.
5. `engineering-manifest.json` handoff reminder + schema/stage-change SSOT backflow warning.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import signal
import subprocess
from pathlib import Path
from typing import Any

FORBIDDEN_STAGED_PATTERNS = (
    (re.compile(r"(^|/)\.env($|\.(?!example$|sample$|template$).+)", re.I), "Secret `.env*` file staged"),
    (re.compile(r"(^|/)dev-docs(/|$)", re.I), "Private `dev-docs/` file staged (must stay gitignored)"),
    (re.compile(r"\.(pem|key|p12|pfx|keystore|sqlite3?-wal|sqlite3?-shm)$", re.I), "Private key or volatile DB WAL staged"),
    (re.compile(r"\.(bak|tmp|orig|rej|swp)$|~$", re.I), "Temporary/backup file staged"),
)
SKIP_OUTPUT_RE = re.compile(r"\b(\d+)\s+skipped\b|\bskipped[=:]\s*([1-9]\d*)\b|\bSKIPPED\b|\b([1-9]\d*)\s+pending\b", re.I)
MECHANICAL_SPLIT_RE = re.compile(r"(?:_part\d+|_extra|_misc|_helpers?\d+|_utils?\d+)\.[a-z]+$", re.I)
CRATE_ALLOW_DEAD_CODE_RE = re.compile(r"#!\[\s*allow\([^\]]*\bdead_code\b[^\]]*\)\s*\]")
HOLLOW_DIR_HINTS = ("/modules/", "/features/", "/repos/", "/services/", "/domains/", "/layouts/")
BARREL_FILENAMES = {"mod.rs", "index.ts", "index.tsx", "index.js", "index.jsx", "__init__.py"}
CODE_EXTS = {".py", ".ts", ".tsx", ".js", ".jsx", ".rs", ".go", ".java", ".vue", ".svelte"}


def run_git(root: Path, args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, encoding="utf-8", errors="replace")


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
    low = rel.lower()
    return (
        "/tests/" in f"/{low}"
        or low.endswith(("_tests.rs", "/tests.rs", ".test.ts", ".test.tsx", ".test.js", ".test.mjs", ".spec.ts", ".spec.tsx"))
        or Path(low).name.startswith("test_")
    )


def _audit_staged_file(root: Path, rel: str, ratchet: dict[str, int], blockers: list[str], warnings: list[str]) -> None:
    for pat, reason in FORBIDDEN_STAGED_PATTERNS:
        if pat.search(rel):
            blockers.append(f"{reason}: `{rel}`")
    fp = root / rel
    ext = fp.suffix.lower()
    if not (fp.is_file() and ext in CODE_EXTS):
        return
    if MECHANICAL_SPLIT_RE.search(rel):
        blockers.append(f"Mechanical line-count split filename (`*_partN`/`*_extra`): `{rel}` — split by domain instead.")
    try:
        raw = fp.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return
    if rel in ratchet and len(raw.splitlines()) > ratchet[rel]:
        blockers.append(f"Legacy ratchet regression: `{rel}` is `{len(raw.splitlines())}`L > cap `{ratchet[rel]}`L.")

    non_empty = [ln.strip() for ln in raw.splitlines() if ln.strip() and not ln.strip().startswith(("//", "#", "/*", "*"))]
    fname_low = fp.name.lower()

    # 1. Block 0-line empty code files anywhere (except Python __init__.py)
    if len(non_empty) == 0 and fname_low != "__init__.py":
        blockers.append(f"Empty 0-line code file: `{rel}` — implement real logic or `git rm` it.")
        return

    # 2. Block 1..4-line hollow module/service/layout shells (except barrel files)
    if any(h in f"/{rel.lower()}" for h in HOLLOW_DIR_HINTS) and fname_low not in BARREL_FILENAMES:
        if len(non_empty) <= 4:
            blockers.append(f"Hollow module shell (`{len(non_empty)}` non-empty lines): `{rel}` — wire real domain logic or delete.")

    # 3. Block file/crate-level #![allow(dead_code)] masking in non-test Rust production files
    if ext == ".rs" and not _is_test_path(rel) and CRATE_ALLOW_DEAD_CODE_RE.search(raw):
        blockers.append(
            f"Dead-code suppression `#![allow(dead_code)]` in production file `{rel}` — wire >=1 live caller in the same commit or delete unused items."
        )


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
    max_batch: int = 30,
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

    staged_code_count = sum(1 for p in staged if Path(p).suffix.lower() in CODE_EXTS)
    if max_batch > 0 and staged_code_count > max_batch:
        msg = (
            f"Large blast-radius batch (`{staged_code_count}` staged code files > `{max_batch}` single-domain guideline). "
            "Prefer 1-domain atomic compile batches (<=15-20 files) so Tier 2 review stays deep and tree stays Always-Green."
        )
        (blockers if strict_batch else warnings).append(msg)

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
            warnings.append("Verification exited 0 but contains SKIPPED tests — downgraded to `PARTIAL`.")
        if pre != post:
            blockers.append("Frozen-Tree Violation: `--cmd` mutated or created files in the working tree!")

    overall = "BLOCKED" if blockers else ("PASS_WITH_WARNINGS" if warnings else "PASS")
    return {
        "root": str(root), "head_sha": head_sha, "overall": overall,
        "staged_count": len(staged), "unstaged_tracked_count": len(unstaged_tracked), "untracked_count": len(untracked),
        "blockers": blockers, "warnings": warnings, "test_result": test_result,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="AI-specific Git pre-commit & frozen-tree guard.")
    parser.add_argument("--root", default=".", help="Git repository root")
    parser.add_argument("--cmd", help="Optional verification/test command to run")
    parser.add_argument("--timeout", type=int, default=180)
    parser.add_argument("--ratchet", help="Optional legacy file line-cap ratchet JSON")
    parser.add_argument("--max-batch", type=int, default=30, help="Warn (or block with --strict-batch) if staged code files exceed this count")
    parser.add_argument("--strict-batch", action="store_true", help="Escalate --max-batch violation from warning to blocker")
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
        print(f"- **Staged**: `{rep['staged_count']}` | **Unstaged Tracked**: `{rep['unstaged_tracked_count']}` | **Untracked**: `{rep['untracked_count']}`")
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
