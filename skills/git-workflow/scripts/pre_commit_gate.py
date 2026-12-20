#!/usr/bin/env python3
"""Zero-config Git pre-commit hygiene & test-receipt gate.

Catches common AI commit/release accidents in <1s without requiring engineering-manifest.json:
1. Blocks staged secrets (.env*, private keys), private `dev-docs/`, and temp/backup files (*.bak, *.tmp).
2. Flags partial/unstaged drift on staged files (staging half a file breaks tested state).
3. Flags conventional co-change warnings (e.g., migrations/schema changed without DB plan/SSOT update).
4. Detects `engineering-manifest.json` and reminds the agent to run `check_project.py` before handoff.
5. Optionally runs a verification command (`--cmd`), auto-downgrading `skipped` tests to `PARTIAL`
   and failing if running tests mutated tracked files in the working tree (Frozen-Tree Receipt Rule).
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
SKIP_OUTPUT_RE = re.compile(
    r"\b(\d+)\s+skipped\b|\bskipped[=:]\s*([1-9]\d*)\b|\bSKIPPED\b|\b([1-9]\d*)\s+pending\b",
    re.I,
)


def run_git(root: Path, args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", *args],
        cwd=root,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )


def run_test_command(root: Path, cmd: str, timeout_sec: int) -> dict[str, Any]:
    kwargs: dict[str, Any] = {
        "cwd": root,
        "shell": True,
        "stdout": subprocess.PIPE,
        "stderr": subprocess.STDOUT,
        "text": True,
        "encoding": "utf-8",
        "errors": "replace",
    }
    if os.name == "nt":
        kwargs["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP
    else:
        kwargs["start_new_session"] = True

    proc = subprocess.Popen(cmd, **kwargs)
    try:
        output, _ = proc.communicate(timeout=timeout_sec)
        exit_code = proc.returncode
        timed_out = False
    except subprocess.TimeoutExpired:
        timed_out = True
        if os.name == "nt":
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], capture_output=True)
        else:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
        output, _ = proc.communicate()
        exit_code = 124

    has_skips = bool(SKIP_OUTPUT_RE.search(output or ""))
    if timed_out or exit_code != 0:
        verdict = "FAIL"
    elif has_skips:
        verdict = "PARTIAL (Tests exited 0 but contain SKIPPED cases — cannot claim full PASS!)"
    else:
        verdict = "PASS"

    return {
        "command": cmd,
        "exit_code": exit_code,
        "timed_out": timed_out,
        "has_skipped_tests": has_skips,
        "verdict": verdict,
        "output_tail": "\n".join((output or "").splitlines()[-35:]),
    }


def evaluate_gate(root: Path, cmd: str | None, timeout_sec: int) -> dict[str, Any]:
    root = root.resolve()
    inside = run_git(root, ["rev-parse", "--is-inside-work-tree"])
    if inside.returncode != 0 or inside.stdout.strip() != "true":
        raise SystemExit(f"ERROR: `{root}` is not inside a Git working tree.")

    rev = run_git(root, ["rev-parse", "--short", "HEAD"])
    head_sha = rev.stdout.strip() if rev.returncode == 0 and rev.stdout.strip() else "(initial-unborn-HEAD)"
    status_proc = run_git(root, ["status", "--porcelain=v1", "-uall"])
    staged: list[str] = []
    unstaged_tracked: list[str] = []
    untracked: list[str] = []
    partially_staged: list[str] = []

    for line in status_proc.stdout.splitlines():
        if len(line) < 4:
            continue
        xy = line[:2]
        path_str = line[3:].strip().strip('"')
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

    blockers: list[str] = []
    warnings: list[str] = []

    inspect_targets = staged if staged else (unstaged_tracked + untracked)
    for rel in staged:
        for pat, reason in FORBIDDEN_STAGED_PATTERNS:
            if pat.search(rel):
                blockers.append(f"{reason}: `{rel}`")

    if partially_staged:
        blockers.append(
            "Partially staged file(s) have unstaged working-tree edits (tested code != committed code): "
            + ", ".join(f"`{p}`" for p in partially_staged)
        )

    has_schema_change = any(
        "migration" in p.lower() or p.endswith(("schema.prisma", "schema.sql"))
        for p in inspect_targets
    )
    has_doc_change = any(p.startswith("docs/") or p.lower().endswith(".md") for p in inspect_targets)
    if has_schema_change and not has_doc_change and (root / "docs").is_dir():
        warnings.append("Schema/migration files changed without updating `docs/` (check DB plan / SSOT sync).")

    ew_manifest = (root / "engineering-manifest.json").is_file()
    if ew_manifest:
        warnings.append(
            "`engineering-manifest.json` detected: stage all triggered `documentation_impact` docs and run "
            "`python scripts/check_project.py --root . --manifest engineering-manifest.json --mode commit --task <ID> --run-checks` before Codex handoff."
        )
        if unstaged_tracked:
            warnings.append(f"Unstaged tracked files present ({len(unstaged_tracked)}); `check_project.py --mode commit` rejects unstaged tracked edits.")

    test_result = None
    if cmd:
        pre_diff = run_git(root, ["status", "--porcelain=v1"]).stdout
        test_result = run_test_command(root, cmd, timeout_sec)
        post_diff = run_git(root, ["status", "--porcelain=v1"]).stdout
        if test_result["exit_code"] != 0:
            blockers.append(f"Verification command failed (`exit={test_result['exit_code']}`).")
        elif test_result["has_skipped_tests"]:
            warnings.append("Verification exited 0 but contains SKIPPED tests — downgraded to `PARTIAL`.")
        if pre_diff != post_diff:
            blockers.append("Frozen-Tree Violation: Running `--cmd` mutated or created files in the working tree after test start!")

    overall = "BLOCKED" if blockers else ("PASS_WITH_WARNINGS" if warnings else "PASS")
    return {
        "root": str(root),
        "head_sha": head_sha,
        "overall": overall,
        "staged_count": len(staged),
        "unstaged_tracked_count": len(unstaged_tracked),
        "untracked_count": len(untracked),
        "staged_files": staged,
        "blockers": blockers,
        "warnings": warnings,
        "test_result": test_result,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Zero-config Git pre-commit & frozen-tree verification gate.")
    parser.add_argument("--root", default=".", help="Git repository root")
    parser.add_argument("--cmd", help="Optional verification/test command to execute")
    parser.add_argument("--timeout", type=int, default=180, help="Timeout in seconds for --cmd")
    parser.add_argument("--format", choices=("md", "json"), default="md", help="Output format")
    args = parser.parse_args()

    report = evaluate_gate(Path(args.root), args.cmd, args.timeout)
    if args.format == "json":
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(f"# Pre-Commit Gate: **{report['overall']}** (`HEAD={report['head_sha']}`)")
        print(f"- **Staged**: `{report['staged_count']}` | **Unstaged Tracked**: `{report['unstaged_tracked_count']}` | **Untracked**: `{report['untracked_count']}`")
        if report["blockers"]:
            print("\n## Blockers (Must Fix Before Commit)")
            for b in report["blockers"]:
                print(f"- [BLOCKER] {b}")
        if report["warnings"]:
            print("\n## Warnings")
            for w in report["warnings"]:
                print(f"- [WARN] {w}")
        if report["test_result"]:
            tr = report["test_result"]
            print(f"\n## Verification Command: **{tr['verdict']}** (`exit={tr['exit_code']}`)")
            if tr["output_tail"]:
                print(f"```text\n{tr['output_tail']}\n```")
    return 1 if report["overall"] == "BLOCKED" else 0


if __name__ == "__main__":
    raise SystemExit(main())
