#!/usr/bin/env python3
"""Zero-dependency AI-specific Git pre-commit & commit-range hard guard (complements lefthook + OSS linters).

1. Empty-stage block (`staged=0`), `--diff-range` Pro-Grader mode, `MM`/`RM` drift & `-z` UTF-8/space-safe Git parsing.
2. Hard secret (`gitleaks`/`secretlint`) & offline Markdown link (`lychee --offline` + `lychee.toml`) subgates.
3. Brace-accurate `#[cfg(test)]` stripping, multi-line `allow`/`expect`/`cfg_attr` & newly added inline suppression blocks.
4. `*[-_]part1`/`*[-_]remaining`/`*[-_]supplement`/`*[-_]extra` split blocks, 0-line blocks & `.rs`/`.py`/`.ts` forwarding-shell blocks.
5. File budget (`<=800L` free, `>1200L` hard cap), multi-line import-stripped batch cap (`21..30` warn, `>30` block), non-zero `skipped`/`ignored` test block, SHA-256 Frozen-Tree check (`--cmd`), and `cargo-modules` DOT module-cycle check (`--check-rust-dag`).
"""
from __future__ import annotations

import argparse
import hashlib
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
    (re.compile(r"\.(bak|tmp|orig|rej|swp)$|~$|\.before-[^/]+\.[a-z0-9]+$", re.I), "Temporary/backup snapshot file staged"),
)

SKIP_OUTPUT_RE = re.compile(
    r"(?i:\b[1-9]\d*\s+(?:skipped|ignored|pending|todo)\b)"
    r"|(?i:\b(?:skipped|ignored|pending|todo)\s*[=:]\s*[1-9]\d*\b)"
    r"|(?:^|\s)(?:SKIPPED|\[\s*SKIPPED\s*\])(?:\s|$)"
    r"|(?m:^test\s+\S+\s+\.\.\.\s+ignored\s*$)"
)
MECHANICAL_SPLIT_RE = re.compile(
    r"[_-](?:part\d+|extra\d*|misc\d*|remaining\d*|supplement\d*|helpers?\d+|utils?\d+)\.[a-z0-9]+$",
    re.I,
)
RUST_SUPPRESSION_RE = re.compile(
    r"#!?\s*\[\s*(?:(?:allow|expect)\s*\(|cfg_attr\s*\([^,]+,\s*(?:allow|expect)\s*\()"
    r"[\s\S]*?\b(?:dead_code|unused_imports|unused_variables|unused|warnings|clippy::all|clippy::cognitive_complexity|clippy::excessive_nesting)\b"
    r"[\s\S]*?\)\s*\)?\s*\]"
)
INLINE_SUPPRESSION_DIFF_RE = re.compile(
    r"(?:(?<!['\"`])(?://|/\*+)\s*(?:biome-ignore|@ts-ignore|@ts-expect-error|eslint-disable|oxlint-(?:disable|ignore)|nolint)\b"
    r"|(?<!['\"`])#\s*noqa(?:\s*:|\s*$)"
    r"|^\s*#!?\s*\[\s*(?:allow|expect)\s*\(\s*(?:clippy::(?:cognitive_complexity|excessive_nesting|all)|dead_code|unused_imports|warnings))"
)
RUST_DUMMY_CONST_RE = re.compile(r"^\s*(?:pub(?:\s*\([^)]*\))?\s+)?(?:const|static)\s+_\s*:", re.M)
RUST_REAL_DEF_RE = re.compile(
    r"^\s*(?:pub(?:\s*\([^)]*\))?\s+)?(?:async\s+)?(?:unsafe\s+)?(?:const\s+)?(?:extern\s+(?:\"[^\"]*\"\s+)?)?"
    r"(?:fn|struct|enum|trait|impl|type|macro_rules!|union)\b"
    r"|^\s*(?:pub(?:\s*\([^)]*\))?\s+)?(?:const|static)\s+[A-Za-z][A-Za-z0-9_]*\s*:"
    r"|^\s*[A-Za-z_][\w:]*!\s*[\(\[\{]",
    re.M,
)
DIFF_PLUS_HEADER_RE = re.compile(r'^\+\+\+ "?b/([^\t"]+)"?\t*$')
HUNK_HEADER_RE = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,\d+)? @@")

RUST_ENTRYPOINTS = {"lib.rs", "main.rs", "mod.rs", "build.rs"}
PY_ENTRYPOINTS = {"__init__.py", "__main__.py", "conftest.py"}
JS_TS_EXTS = {".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".mts", ".cts"}
CODE_EXTS = JS_TS_EXTS | {".py", ".rs", ".go", ".java", ".php", ".vue", ".svelte"}
TS_DESIGN_SYSTEM_BARREL_SUFFIXES = (
    "/components/ui/index.ts", "/components/common/index.ts", "/layouts/index.ts",
    "/src/index.ts", "/src/main.ts", "/src/main.tsx",
)
FILE_WARN_LINES = 800
FILE_HARD_CAP_LINES = 1200
TEST_FILE_HARD_CAP_LINES = 1500
SNAPSHOT_PRUNE_DIRS = {
    ".git", ".hg", ".svn", "node_modules", ".next", ".nuxt", "dist", "build",
    "out", "target", ".venv", "venv", "env", "__pycache__", ".pytest_cache",
    ".mypy_cache", ".ruff_cache", ".complexipy_cache", ".jscpd", ".turbo",
    ".cache", "coverage", "vendor", "third_party",
}


def run_git(root: Path, args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-c", "core.quotepath=false", *args],
        cwd=root, capture_output=True, text=True, encoding="utf-8", errors="replace",
    )


def _read_git_blob(root: Path, rev_and_path: str) -> str | None:
    res = subprocess.run(["git", "-c", "core.quotepath=false", "show", rev_and_path], cwd=root, capture_output=True)
    return res.stdout.decode("utf-8", errors="replace").replace("\r\n", "\n") if res.returncode == 0 else None


def _discover_node_bin_dirs(root: Path) -> list[Path]:
    bins: list[Path] = []
    for pattern in ("package.json", "*/package.json", "*/*/package.json"):
        for pkg in sorted(root.glob(pattern)):
            bdir = pkg.parent / "node_modules" / ".bin"
            if bdir.is_dir() and bdir not in bins:
                bins.append(bdir)
    return bins


def _find_tool(root: Path, names: tuple[str, ...]) -> str | None:
    for n in names:
        hit = shutil.which(n)
        if hit:
            return hit
    winget = Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft" / "WinGet" / "Links" if os.name == "nt" else Path("/nonexistent")
    extra_dirs = [Path.home() / ".cargo" / "bin", Path.home() / ".local" / "bin", winget, *_discover_node_bin_dirs(root)]
    exts = (".exe", ".cmd", "") if os.name == "nt" else ("",)
    for d in extra_dirs:
        for n in names if d.is_dir() else ():
            cand = next((d / f"{n}{ext}" for ext in exts if (d / f"{n}{ext}").is_file()), None)
            if cand:
                return str(cand)
    return None


def _parse_porcelain_z(root: Path) -> tuple[list[str], list[str], list[str], list[str]]:
    raw = subprocess.run(
        ["git", "-c", "core.quotepath=false", "status", "--porcelain=v1", "-z", "-uall"],
        cwd=root, capture_output=True,
    ).stdout.decode("utf-8", errors="replace")
    entries = raw.split("\0")
    staged, unstaged, untracked, partial = [], [], [], []
    i = 0
    while i < len(entries):
        rec = entries[i]
        i += 1
        if len(rec) < 4:
            continue
        xy, path_str = rec[:2], rec[3:]
        if xy[0] in ("R", "C") and i < len(entries):
            i += 1
        if xy == "??":
            untracked.append(path_str)
            continue
        if xy[0] != " ":
            staged.append(path_str)
        if xy[1] != " ":
            unstaged.append(path_str)
        if xy[0] != " " and xy[1] != " ":
            partial.append(path_str)
    return staged, unstaged, untracked, partial


def _parse_diff_name_status_z(stdout_bytes: bytes) -> list[tuple[str, str, str | None]]:
    tokens = stdout_bytes.decode("utf-8", errors="replace").split("\0")
    items: list[tuple[str, str, str | None]] = []
    i = 0
    while i < len(tokens):
        st = tokens[i].strip()
        i += 1
        if not st or i >= len(tokens):
            continue
        if st[0] in ("R", "C") and i + 1 < len(tokens):
            items.append((st[0], tokens[i + 1], tokens[i]))
            i += 2
        else:
            items.append((st[0], tokens[i], None))
            i += 1
    return items


def _is_test_path(rel: str) -> bool:
    low = rel.lower().replace("\\", "/")
    return (
        "/tests/" in f"/{low}"
        or "/__tests__/" in f"/{low}"
        or low.endswith(("_tests.rs", "/tests.rs", ".test.ts", ".test.tsx", ".test.js", ".test.mjs", ".spec.ts", ".spec.tsx", ".spec.js"))
        or Path(low).name.startswith("test_")
    )


def _is_declarative_exempt(rel: str) -> bool:
    norm = f"/{rel.lower().replace(chr(92), '/')}"
    ext = Path(norm).suffix
    if norm.endswith((".d.ts", "/tokens.css", ".sql", ".json", ".gen.ts", ".pb.go", ".pb.rs")) or "/__generated__/" in norm:
        return True
    if ("/migrations/" in norm or "/alembic/versions/" in norm) and ext in {".sql", ".py", ".ts", ".js"}:
        return True
    return ("/locales/" in norm or "/i18n/" in norm) and ext in {".json", ".ts", ".js"}


def _skip_rust_raw_or_quoted_string(raw: str, i: int) -> int | None:
    n = len(raw)
    if raw[i] == "r" and (i + 1 < n) and raw[i + 1] in ('"', "#"):
        j = i + 1
        while j < n and raw[j] == "#":
            j += 1
        if j < n and raw[j] == '"':
            close_seq = '"' + ("#" * (j - i - 1))
            end_s = raw.find(close_seq, j + 1)
            return n if end_s == -1 else end_s + len(close_seq)
    if raw[i] == '"':
        j = i + 1
        while j < n and raw[j] != '"':
            j += 2 if raw[j] == "\\" else 1
        return min(j + 1, n)
    return None


def _skip_rust_comment_or_string(raw: str, i: int) -> int | None:
    n = len(raw)
    nxt = raw[i + 1] if i + 1 < n else ""
    if raw[i] == "/" and nxt == "/":
        nl = raw.find("\n", i + 2)
        return n if nl == -1 else nl + 1
    if raw[i] == "/" and nxt == "*":
        end_c = raw.find("*/", i + 2)
        return n if end_c == -1 else end_c + 2
    return _skip_rust_raw_or_quoted_string(raw, i)


def _advance_past_rust_item_end(raw: str, pos: int) -> int:
    n, depth, attr_depth, saw_brace, i = len(raw), 0, 0, False, pos
    while i < n:
        jumped = _skip_rust_comment_or_string(raw, i)
        if jumped is not None:
            i = jumped
            continue
        ch = raw[i]
        if ch in ("[", "]"):
            attr_depth = max(0, attr_depth + (1 if ch == "[" else -1))
        elif attr_depth == 0 and ch == "{":
            depth += 1
            saw_brace = True
        elif attr_depth == 0 and ch == "}" and depth > 0:
            depth -= 1
            if saw_brace and depth == 0:
                return i + 1
        elif attr_depth == 0 and ch == ";" and depth == 0 and not saw_brace:
            return i + 1
        i += 1
    return n


def _strip_rust_cfg_test_items(raw: str) -> tuple[str, set[int]]:
    cfg_re = re.compile(r"#\[\s*cfg\s*\(\s*test\s*\)\s*\]")
    chars = list(raw)
    test_lines: set[int] = set()
    pos = 0
    while True:
        m = cfg_re.search(raw, pos)
        if not m:
            break
        line_start = raw.rfind("\n", 0, m.start()) + 1
        if raw[line_start : m.start()].strip().startswith("//"):
            pos = m.end()
            continue
        end_idx = _advance_past_rust_item_end(raw, m.end())
        test_lines.update(range(raw.count("\n", 0, m.start()) + 1, raw.count("\n", 0, end_idx) + 2))
        for k in range(m.start(), end_idx):
            chars[k] = "\n" if chars[k] == "\n" else " "
        pos = end_idx
    return "".join(chars), test_lines


def _is_rust_parent_module_entrypoint(fp: Path, prod_rs: str) -> bool:
    if fp.name.lower() in RUST_ENTRYPOINTS:
        return True
    sibling_dir = fp.parent / fp.stem
    has_children = sibling_dir.is_dir() and any(sibling_dir.glob("*.rs"))
    return bool(has_children and re.search(r"^\s*(?:pub(?:\s*\([^)]*\))?\s+)?mod\s+[A-Za-z_]\w*\s*;", prod_rs, re.M))


def _is_python_forwarding_shell(raw: str) -> bool:
    cleaned = re.sub(r'(?s)"""[\s\S]*?"""|\'\'\'[\s\S]*?\'\'\'', "", raw)
    cleaned = re.sub(r"(?m)#.*$", "", cleaned)
    cleaned = re.sub(r"(?m)^\s*from\s+[A-Za-z0-9_.]+\s+import\s+\([\s\w,*]*\)\s*$", "", cleaned)
    cleaned = re.sub(r"(?m)^\s*from\s+[A-Za-z0-9_.]+\s+import\s+[\w\s,*]+\s*$", "", cleaned)
    cleaned = re.sub(r"(?m)^\s*import\s+[\w\s,.*]+\s*$", "", cleaned)
    cleaned = re.sub(r"(?ms)^\s*__all__\s*=\s*[\[\(][\s\S]*?[\]\)]\s*$", "", cleaned)
    cleaned = re.sub(r"(?m)^\s*_[A-Za-z0-9_]*\s*=\s*[^\n]+$", "", cleaned)
    return cleaned.strip() == ""


def _is_ts_forwarding_shell(rel: str, raw: str) -> bool:
    norm = f"/{rel.replace(chr(92), '/')}"
    if norm.endswith(".d.ts") or "export" not in raw or any(norm.endswith(sfx) for sfx in TS_DESIGN_SYSTEM_BARREL_SUFFIXES):
        return False
    cleaned = re.sub(r"(?s)/\*[\s\S]*?\*/", "", raw)
    cleaned = re.sub(r"(?m)//.*$", "", cleaned)
    cleaned = re.sub(r"""(?m)^\s*import\s+(?:type\s+)?(?:[\w*\s,{}$]+\s+from\s+)?['"][^'"]+['"]\s*;?\s*$""", "", cleaned)
    cleaned = re.sub(r"""(?m)^\s*export\s+(?:type\s+)?(?:\*(?:\s+as\s+\w+)?|\{[\w\s,*$]+\})\s+from\s+['"][^'"]+['"]\s*;?\s*$""", "", cleaned)
    cleaned = re.sub(r"""(?m)^\s*export\s+\{[\w\s,*$]+\}\s*;?\s*$""", "", cleaned)
    cleaned = re.sub(r"(?m)^\s*(?:const|let|var)\s+_[A-Za-z0-9_]*\s*=\s*[^;\n]+;?\s*$", "", cleaned)
    return cleaned.strip() == ""


def _normalize_non_import_code(raw: str, ext: str) -> str:
    s = raw
    if ext == ".py":
        s = re.sub(r"(?m)#.*$", "", s)
        s = re.sub(r"(?m)^\s*from\s+[A-Za-z0-9_.]+\s+import\s+\([\s\w,*]*\)[ \t]*$", "", s)
        s = re.sub(r"(?m)^\s*from\s+[A-Za-z0-9_.]+\s+import\s+[A-Za-z0-9_,\s*]+[ \t]*$", "", s)
        s = re.sub(r"(?m)^\s*import\s+[A-Za-z0-9_.,\s]+[ \t]*$", "", s)
    elif ext == ".rs":
        s = re.sub(r"(?s)/\*[\s\S]*?\*/", "", re.sub(r"(?m)//.*$", "", s))
        s = re.sub(r"(?m)^\s*(?:pub(?:\s*\([^)]*\))?\s+)?use\s+[\w\s:*{},=]+;", "", s)
        s = re.sub(r"(?m)^\s*(?:pub(?:\s*\([^)]*\))?\s+)?mod\s+[A-Za-z_]\w*\s*;", "", s)
    elif ext in JS_TS_EXTS:
        s = re.sub(r"(?s)/\*[\s\S]*?\*/", "", re.sub(r"(?m)//.*$", "", s))
        s = re.sub(r"""(?m)^\s*import\s+(?:type\s+)?[\w*\s,{}$]+\s+from\s+['"][^'"]+['"]\s*;?[ \t]*$""", "", s)
        s = re.sub(r"""(?m)^\s*export\s+(?:type\s+)?(?:\*(?:\s+as\s+\w+)?|\{[\w\s,*$]+\})\s+from\s+['"][^'"]+['"]\s*;?[ \t]*$""", "", s)
    elif ext == ".go":
        s = re.sub(r"(?s)/\*[\s\S]*?\*/", "", re.sub(r"(?m)//.*$", "", s))
        s = re.sub(r'(?m)^\s*import\s+(?:[A-Za-z0-9_.]+\s+)?"[^"]+"\s*$', "", s)
        s = re.sub(r'(?ms)^\s*import\s*\((?:\s*(?:[A-Za-z0-9_.]+\s+)?"[^"]+"\s*)*\)', "", s)
    return re.sub(r"\s+", "", s)


def _check_file_line_budget(rel: str, total_lines: int, ratchet: dict[str, int], blockers: list[str], warnings: list[str]) -> None:
    if rel in ratchet and total_lines > ratchet[rel]:
        blockers.append(f"Legacy ratchet regression: `{rel}` is `{total_lines}`L > cap `{ratchet[rel]}`L.")
    if _is_declarative_exempt(rel):
        return
    if _is_test_path(rel):
        if total_lines > TEST_FILE_HARD_CAP_LINES and rel not in ratchet:
            blockers.append(f"Mega test-file cap exceeded: `{rel}` is `{total_lines}`L > `{TEST_FILE_HARD_CAP_LINES}`L. Split test suite by feature/scenario.")
        return
    if total_lines > FILE_HARD_CAP_LINES and rel not in ratchet:
        blockers.append(f"God-file hard cap exceeded: `{rel}` is `{total_lines}`L > `{FILE_HARD_CAP_LINES}`L. Split along cohesive domain boundaries.")
    elif total_lines > FILE_WARN_LINES:
        warnings.append(f"Large file notice: `{rel}` is `{total_lines}`L (`800..1200`L zone — fine for cohesive flat single-page forms/transactions).")


def _check_rust_prod_file(rel: str, raw: str, fp: Path, blockers: list[str]) -> set[int]:
    prod_rs, test_lines = _strip_rust_cfg_test_items(raw)
    prod_no_dummy = RUST_DUMMY_CONST_RE.sub("", prod_rs)
    if not _is_rust_parent_module_entrypoint(fp, prod_rs) and not RUST_REAL_DEF_RE.search(prod_no_dummy):
        blockers.append(f"Pure forwarding/re-export shell (`0` real fn/struct/enum/trait/impl/const definitions): `{rel}` — update callers directly and delete forwarding shells.")
    supp_m = RUST_SUPPRESSION_RE.search(prod_rs)
    if supp_m:
        snippet = " ".join(supp_m.group(0).split())[:80]
        blockers.append(f"Rust linter suppression (`{snippet}`) in production file `{rel}` — enforce `-F dead_code -F unused_imports` and fix root cause instead of silencing.")
    return test_lines


def _audit_target_file(root: Path, rel: str, raw: str, fp: Path, ratchet: dict[str, int], blockers: list[str], warnings: list[str]) -> set[int]:
    for pat, reason in FORBIDDEN_STAGED_PATTERNS:
        if pat.search(rel):
            blockers.append(f"{reason}: `{rel}`")
    ext = Path(rel).suffix.lower()
    if ext not in CODE_EXTS:
        return set()
    if MECHANICAL_SPLIT_RE.search(rel):
        blockers.append(f"Mechanical split filename (`*[-_]partN` / `*[-_]remaining` / `*[-_]supplement` / `*[-_]extra`): `{rel}` — name modules by business domain instead.")

    _check_file_line_budget(rel, len(raw.splitlines()), ratchet, blockers, warnings)
    non_empty = [ln.strip() for ln in raw.splitlines() if ln.strip() and not ln.strip().startswith(("//", "#", "/*", "*"))]
    fname_low = Path(rel).name.lower()
    if not non_empty and fname_low != "__init__.py":
        blockers.append(f"Empty 0-line code file: `{rel}` — implement real logic or `git rm` it.")
        return set()
    if _is_test_path(rel):
        return set()
    if ext == ".rs":
        return _check_rust_prod_file(rel, raw, fp, blockers)
    if ext == ".py" and fname_low not in PY_ENTRYPOINTS and _is_python_forwarding_shell(raw):
        blockers.append(f"Pure import-forwarding shell (`0` real definitions): `{rel}` — import directly from source module.")
    elif ext in JS_TS_EXTS and _is_ts_forwarding_shell(rel, raw):
        blockers.append(f"Pure barrel/re-export forwarding shell: `{rel}` — import directly from concrete module (only UI design-system primitive `index.ts` is allowed).")
    return set()


def _scan_diff_added_suppressions(root: Path, diff_args: list[str], test_lines_by_file: dict[str, set[int]], blockers: list[str]) -> None:
    diff_out = run_git(root, ["diff", *diff_args, "-M85%", "--unified=0"]).stdout
    cur_file: str | None = None
    cur_line = 0
    for line in diff_out.splitlines():
        if line.startswith("+++ /dev/null"):
            cur_file = None
            continue
        hdr_m = DIFF_PLUS_HEADER_RE.match(line)
        if hdr_m:
            cur_file = hdr_m.group(1)
            continue
        hm = HUNK_HEADER_RE.match(line)
        if hm:
            cur_line = int(hm.group(1))
            continue
        if not (cur_file and line.startswith("+") and not line.startswith("+++")):
            continue
        ln_no = cur_line
        cur_line += 1
        body = line[1:]
        is_prod_code = Path(cur_file).suffix.lower() in CODE_EXTS and not _is_test_path(cur_file)
        if is_prod_code and ln_no not in test_lines_by_file.get(cur_file, set()) and INLINE_SUPPRESSION_DIFF_RE.search(body):
            blockers.append(f"Inline linter suppression added in `{cur_file}:{ln_no}` (`{body.strip()[:90]}`) — fix the underlying nesting/complexity/dead-code issue instead of silencing the linter.")


def _is_mechanical_import_only_change(root: Path, kind: str, cur_path: str, old_path: str | None, old_ref: str, head_rev: str | None, file_texts: dict[str, str]) -> bool:
    if kind in ("A", "D"):
        return False
    ext = Path(cur_path).suffix.lower()
    new_txt = file_texts.get(cur_path) or (_read_git_blob(root, f"{head_rev}:{cur_path}") if head_rev else None)
    old_txt = _read_git_blob(root, f"{old_ref}:{old_path or cur_path}")
    if old_txt is None or new_txt is None:
        return False
    return old_txt == new_txt or _normalize_non_import_code(old_txt, ext) == _normalize_non_import_code(new_txt, ext)


def _audit_diff_suppressions_and_blast(
    root: Path,
    diff_items: list[tuple[str, str, str | None]],
    diff_args: list[str],
    base_rev: str | None,
    head_rev: str | None,
    test_lines_by_file: dict[str, set[int]],
    file_texts: dict[str, str],
    warn_batch: int,
    hard_batch: int,
    blockers: list[str],
    warnings: list[str],
) -> tuple[int, int]:
    if not diff_items:
        return 0, 0
    _scan_diff_added_suppressions(root, diff_args, test_lines_by_file, blockers)
    substantive = mechanical = 0
    old_ref = base_rev or "HEAD"
    for kind, cur_path, old_path in diff_items:
        if Path(cur_path).suffix.lower() not in CODE_EXTS:
            continue
        if _is_mechanical_import_only_change(root, kind, cur_path, old_path, old_ref, head_rev, file_texts):
            mechanical += 1
        else:
            substantive += 1

    if hard_batch > 0 and substantive > hard_batch:
        blockers.append(f"Substantive blast-radius hard cap exceeded (`{substantive}` logic-modified code files > `{hard_batch}` hard cap; `{mechanical}` pure rename/import-sync files were auto-exempted). Split into single-domain compile-green commits.")
    elif warn_batch > 0 and substantive > warn_batch:
        warnings.append(f"Substantive blast-radius notice (`{substantive}` logic-modified code files in `{warn_batch + 1}..{hard_batch}` warning band; `{mechanical}` pure rename/import-sync files were auto-exempted).")
    return substantive, mechanical


def _run_secret_subgate(
    root: Path, changed_paths: list[str], is_staged_mode: bool, diff_range: str | None, blockers: list[str], *, snapshot_mode: bool = False
) -> None:
    gitleaks_bin = _find_tool(root, ("gitleaks",))
    if gitleaks_bin:
        if snapshot_mode:
            args = ["detect", "--no-git", "--source", ".", "--no-banner", "--redact"]
        elif is_staged_mode:
            args = ["protect", "--staged", "--no-banner", "--redact"]
        else:
            args = ["detect", "--source", ".", f"--log-opts={diff_range or 'HEAD~1..HEAD'}", "--no-banner", "--redact"]
        res = subprocess.run([gitleaks_bin, *args], cwd=root, capture_output=True, text=True, encoding="utf-8", errors="replace")
        if res.returncode != 0:
            tail = "\n".join((res.stdout + "\n" + res.stderr).strip().splitlines()[-10:])
            blockers.append(f"`gitleaks` detected secret(s) (`exit={res.returncode}`): {tail}")
        return
    secretlint_bin = _find_tool(root, ("secretlint",))
    if not secretlint_bin:
        blockers.append("Mandatory secret scanner missing: install `gitleaks` (`winget install --id Gitleaks.Gitleaks -e` / `brew install gitleaks`) before committing.")
        return
    existing = [p for p in changed_paths if (root / p).is_file()]
    if not existing:
        return
    cmd = (["cmd", "/c", secretlint_bin] if os.name == "nt" and secretlint_bin.endswith(".cmd") else [secretlint_bin]) + existing
    res = subprocess.run(cmd, cwd=root, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if res.returncode != 0:
        blockers.append(f"`secretlint` detected secret(s) in staged files (`exit={res.returncode}`).")


def _collect_live_md_targets(root: Path, changed_paths: list[str]) -> list[str]:
    skip_segs = {"node_modules", "target", "dist", ".git", ".venv", ".complexipy_cache", "archive"}
    candidates: set[Path] = set()
    for p in (root / "AGENTS.md", root / "README.md", *root.rglob("AGENTS.md")):
        if p.is_file() and not (set(p.relative_to(root).parts) & skip_segs):
            candidates.add(p)
    docs_dir = root / "docs"
    for pat in (("vision.md", "project-charter.md", "progress.md", "*-plan.md", "*-ssot.md", "stages/**/*.md") if docs_dir.is_dir() else ()):
        for p in docs_dir.glob(pat):
            if p.is_file() and not (set(p.relative_to(root).parts) & skip_segs):
                candidates.add(p)
    for rel in changed_paths:
        if rel.lower().endswith(".md") and (root / rel).is_file():
            candidates.add(root / rel)
    return sorted(p.relative_to(root).as_posix() for p in candidates)


def _run_lychee_subgate(root: Path, changed_paths: list[str], blockers: list[str]) -> None:
    lychee_bin = _find_tool(root, ("lychee",))
    if not lychee_bin:
        blockers.append("Mandatory offline doc-link checker `lychee` missing (`winget install --id lycheeverse.lychee -e` / `brew install lychee`) — required when modifying Markdown or moving/deleting files.")
        return
    md_targets = _collect_live_md_targets(root, changed_paths)
    if not md_targets:
        return
    cp_cfg = Path(__file__).resolve().parents[2] / "fullstack-workflow" / "configs" / "lychee.toml"
    cfg_args = ["--config", "lychee.toml"] if (root / "lychee.toml").is_file() else (["--config", str(cp_cfg)] if cp_cfg.is_file() else ["--include-fragments"])
    res = subprocess.run([lychee_bin, *cfg_args, "--offline", "--no-progress", *md_targets], cwd=root, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if res.returncode != 0:
        tail = "\n".join((res.stdout + "\n" + res.stderr).strip().splitlines()[-12:])
        blockers.append(f"`lychee --offline` detected broken local Markdown links/anchors (never use `file.rs:30` colon-line syntax in links):\n{tail}")


def _run_hard_oss_subgates(root: Path, changed_paths: list[str], has_deletes_or_renames: bool, is_staged_mode: bool, diff_range: str | None, blockers: list[str]) -> None:
    if not changed_paths and not has_deletes_or_renames:
        return
    _run_secret_subgate(root, changed_paths, is_staged_mode, diff_range, blockers)
    if any(p.lower().endswith(".md") for p in changed_paths) or has_deletes_or_renames:
        _run_lychee_subgate(root, changed_paths, blockers)


def _tarjan_cycles(adj: dict[str, set[str]]) -> list[list[str]]:
    idx_counter = [0]
    index_map: dict[str, int] = {}
    lowlink: dict[str, int] = {}
    stack: list[str] = []
    on_stack: set[str] = set()
    cycles: list[list[str]] = []

    def visit(v: str) -> None:
        index_map[v] = lowlink[v] = idx_counter[0]
        idx_counter[0] += 1
        stack.append(v)
        on_stack.add(v)
        for w in sorted(adj.get(v, ())):
            if w not in index_map:
                visit(w)
                lowlink[v] = min(lowlink[v], lowlink[w])
            elif w in on_stack:
                lowlink[v] = min(lowlink[v], index_map[w])
        if lowlink[v] != index_map[v]:
            return
        scc: list[str] = []
        while True:
            w = stack.pop()
            on_stack.remove(w)
            scc.append(w)
            if w == v:
                break
        if len(scc) > 1:
            cycles.append(list(reversed(scc)))

    for node in sorted(adj):
        if node not in index_map:
            visit(node)
    return cycles


def _enclosing_rust_mod(item_path: str, mod_nodes: set[str], domain_depth: int) -> str:
    parts = item_path.split("::")
    for k in range(len(parts), 0, -1):
        cand = "::".join(parts[:k])
        if cand in mod_nodes:
            return "::".join(cand.split("::")[: 1 + domain_depth]) if domain_depth > 0 else cand
    return parts[0]


def _find_cargo_workspace_dir(root: Path, crate_dir: Path) -> Path:
    ws_dir = crate_dir
    for anc in [crate_dir, *crate_dir.parents]:
        if (anc / "Cargo.toml").is_file():
            ws_dir = anc
        if anc == root:
            break
    return ws_dir


def _build_rust_mod_adj(dot_stdout: str, pkg_name: str, domain_depth: int) -> dict[str, set[str]]:
    mod_nodes = set(re.findall(r'^\s*"([^"]+)"\s*\[[^\]]*\];\s*//\s*"(?:mod|crate)"\s*node', dot_stdout, re.M)) | {pkg_name}
    adj: dict[str, set[str]] = {}
    for raw_src, raw_dst in re.findall(r'"([^"]+)"\s*->\s*"([^"]+)"\s*\[label="uses"', dot_stdout):
        src = _enclosing_rust_mod(raw_src, mod_nodes, domain_depth)
        dst = _enclosing_rust_mod(raw_dst, mod_nodes, domain_depth)
        if src == dst or dst.startswith(f"{src}::") or src.startswith(f"{dst}::"):
            continue
        adj.setdefault(src, set()).add(dst)
        adj.setdefault(dst, set())
    return adj


def check_rust_module_dag(root: Path, domain_depth: int = 0) -> list[str]:
    if domain_depth == 0:
        rg_path = Path(__file__).resolve().parents[2] / "fullstack-workflow" / "scripts" / "run_guardrails.py"
        if rg_path.is_file():
            import importlib.util
            spec = importlib.util.spec_from_file_location("fw_run_guardrails", rg_path)
            if spec and spec.loader:
                mod = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(mod)
                targets = mod.discover_workspace_targets(root)
                topo_cfg = mod._load_topology_manifest(root)
                return mod.check_rust_three_tier_dag(root, targets["cargo_roots"], topo_cfg)
    cargo_bin = _find_tool(root, ("cargo",))
    if not cargo_bin or not _find_tool(root, ("cargo-modules",)):
        return ["`cargo-modules` is not installed (`cargo binstall -y cargo-modules` / `cargo install cargo-modules --locked`)."]
    cargo_tomls = [p for p in sorted(root.rglob("Cargo.toml")) if not (set(p.relative_to(root).parts) & {"target", "node_modules", ".git"})]
    blockers: list[str] = []

    for ct in cargo_tomls:
        pkg_m = re.search(r'(?ms)^\[package\]\s+.*?^\s*name\s*=\s*"([^"]+)"', ct.read_text(encoding="utf-8", errors="ignore"))
        if not pkg_m or not (ct.parent / "src" / "lib.rs").is_file():
            continue
        pkg_name = pkg_m.group(1)
        res = subprocess.run(
            [cargo_bin, "modules", "dependencies", "-p", pkg_name, "--lib", "--no-externs", "--no-sysroot", "--no-owns"],
            cwd=_find_cargo_workspace_dir(root, ct.parent), capture_output=True, text=True, encoding="utf-8", errors="replace",
        )
        if res.returncode != 0:
            tail = "\n".join((res.stdout + "\n" + res.stderr).strip().splitlines()[-8:])
            blockers.append(f"`cargo modules dependencies -p {pkg_name}` failed (`exit={res.returncode}`):\n{tail}")
            continue
        for cyc in _tarjan_cycles(_build_rust_mod_adj(res.stdout, pkg_name, domain_depth))[:5]:
            blockers.append(f"Rust module dependency cycle in `{pkg_name}`: `{' -> '.join([*cyc, cyc[0]])}`")
    return blockers


def _snapshot_worktree_digest(root: Path) -> str:
    staged, unstaged, untracked, _ = _parse_porcelain_z(root)
    h = hashlib.sha256()
    for p in sorted(set(staged + unstaged + untracked)):
        h.update(p.encode("utf-8", errors="replace") + b"\0")
        fp = root / p
        if fp.is_file():
            h.update(fp.read_bytes())
        h.update(b"\n")
    return h.hexdigest()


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
            os.killpg(proc.pid, signal.SIGKILL)
        output, _ = proc.communicate()
    has_skips = bool(SKIP_OUTPUT_RE.search(output or ""))
    verdict = "FAIL" if (timed_out or exit_code != 0) else ("PARTIAL (SKIPPED tests detected)" if has_skips else "PASS")
    return {
        "command": cmd, "exit_code": exit_code, "timed_out": timed_out,
        "has_skipped_tests": has_skips, "verdict": verdict,
        "output_tail": "\n".join((output or "").splitlines()[-30:]),
    }


def _resolve_diff_targets(
    root: Path, head_sha: str, staged: list[str], diff_range: str | None, blockers: list[str]
) -> tuple[list[tuple[str, str, str | None]], list[str], str | None, str | None]:
    if diff_range is None:
        if head_sha == "(initial-unborn-HEAD)":
            return [("A", p, None) for p in staged], ["--cached"], None, None
        ns = subprocess.run(["git", "-c", "core.quotepath=false", "diff", "--cached", "-M85%", "--name-status", "-z"], cwd=root, capture_output=True).stdout
        return _parse_diff_name_status_z(ns), ["--cached"], None, None

    if ".." in diff_range:
        parts = diff_range.split("...", 1) if "..." in diff_range else diff_range.split("..", 1)
        base_rev, head_rev = parts[0] or "HEAD~1", parts[1] or "HEAD"
    else:
        base_rev, head_rev = f"{diff_range}~1", diff_range
    ns_res = subprocess.run(["git", "-c", "core.quotepath=false", "diff", "-M85%", "--name-status", "-z", diff_range], cwd=root, capture_output=True)
    if ns_res.returncode != 0:
        blockers.append(f"Invalid `--diff-range {diff_range}`: {ns_res.stderr.decode('utf-8', 'replace').strip()}")
        return [], [diff_range], base_rev, head_rev
    return _parse_diff_name_status_z(ns_res.stdout), [diff_range], base_rev, head_rev


def _load_target_content(root: Path, rel: str, is_staged_mode: bool, head_rev: str | None) -> str | None:
    ref = f":{rel}" if is_staged_mode else (f"{head_rev}:{rel}" if head_rev else "")
    raw = _read_git_blob(root, ref) if ref else None
    if raw is not None:
        return raw
    fp = root / rel
    return fp.read_text(encoding="utf-8", errors="ignore") if fp.is_file() else None


def _append_governance_warnings(root: Path, targets: list[str], unstaged_tracked: list[str], warnings: list[str]) -> None:
    has_docs = (root / "docs").is_dir()
    if has_docs and any("/migrations/" in f"/{p.lower()}" or p.endswith(("schema.prisma", "schema.sql")) for p in targets):
        if not any(p.startswith("docs/") or p.lower().endswith(".md") for p in targets):
            warnings.append("Schema/migration changed without updating `docs/` (sync `docs/database-design-plan.md` + `Correction Log`).")
    if has_docs and any(p.startswith("docs/stages/") for p in targets):
        master_docs = {"docs/database-design-plan.md", "docs/backend-ssot.md", "docs/backend-architecture.md", "docs/frontend-skeleton-plan.md"}
        if not (set(targets) & master_docs):
            warnings.append("Stage SSOT modified without touching top-level skeleton SSOTs — verify Upward SSOT Backflow.")
    if (root / "engineering-manifest.json").is_file():
        warnings.append("`engineering-manifest.json` detected: run `check_project.py --mode commit --run-checks` before handoff.")
        if unstaged_tracked:
            warnings.append(f"Unstaged tracked files present ({len(unstaged_tracked)}); `check_project.py` rejects unstaged edits.")


def _execute_frozen_tree_cmd(root: Path, cmd: str, timeout_sec: int, blockers: list[str]) -> dict[str, Any]:
    pre_digest = _snapshot_worktree_digest(root)
    tr = run_test_command(root, cmd, timeout_sec)
    post_digest = _snapshot_worktree_digest(root)
    if tr["exit_code"] != 0:
        blockers.append(f"Verification command failed (`exit={tr['exit_code']}`).")
    elif tr["has_skipped_tests"]:
        blockers.append("Verification exited 0 but contains SKIPPED/IGNORED tests — fake-green skips are blocked.")
    if pre_digest != post_digest:
        blockers.append("Frozen-Tree Violation: `--cmd` mutated or created files in the working tree!")
    return tr


def _audit_diff_files(
    root: Path,
    diff_items: list[tuple[str, str, str | None]],
    is_staged_mode: bool,
    head_rev: str | None,
    ratchet: dict[str, int],
    blockers: list[str],
    warnings: list[str],
) -> tuple[dict[str, set[int]], dict[str, str]]:
    test_lines_by_file: dict[str, set[int]] = {}
    file_texts: dict[str, str] = {}
    for kind, rel, _ in diff_items:
        raw = None if kind == "D" else _load_target_content(root, rel, is_staged_mode, head_rev)
        if raw is None:
            continue
        file_texts[rel] = raw
        tlines = _audit_target_file(root, rel, raw, root / rel, ratchet, blockers, warnings)
        if tlines:
            test_lines_by_file[rel] = tlines
    return test_lines_by_file, file_texts


def _scan_file_inline_suppressions(rel: str, raw: str, test_lines: set[int], blockers: list[str]) -> None:
    for ln_no, body in enumerate(raw.splitlines(), 1):
        if ln_no not in test_lines and INLINE_SUPPRESSION_DIFF_RE.search(body):
            blockers.append(
                f"Inline linter suppression in `{rel}:{ln_no}` (`{body.strip()[:90]}`) — "
                "fix the underlying nesting/complexity/dead-code issue instead of silencing the linter."
            )


def _audit_snapshot_tree(root: Path, ratchet: dict[str, int], blockers: list[str], warnings: list[str]) -> list[str]:
    rel_files: list[str] = []
    for cur, dnames, fnames in os.walk(root, topdown=True, followlinks=False):
        dnames[:] = sorted(d for d in dnames if d not in SNAPSHOT_PRUNE_DIRS)
        for fn in sorted(fnames):
            fp = Path(cur) / fn
            rel = fp.relative_to(root).as_posix()
            rel_files.append(rel)
            raw = fp.read_text(encoding="utf-8", errors="ignore")
            tlines = _audit_target_file(root, rel, raw, fp, ratchet, blockers, warnings)
            if fp.suffix.lower() in CODE_EXTS and not _is_test_path(rel):
                _scan_file_inline_suppressions(rel, raw, tlines, blockers)
    return rel_files


def _evaluate_snapshot_gate(
    root: Path,
    cmd: str | None,
    timeout_sec: int,
    ratchet: dict[str, int],
    skip_oss_subgates: bool,
    check_rust_dag_flag: bool,
    rust_dag_depth: int,
    in_git: bool,
) -> dict[str, Any]:
    head_sha = (run_git(root, ["rev-parse", "--short", "HEAD"]).stdout.strip() or "(snapshot)") if in_git else "(gitless-snapshot)"
    blockers: list[str] = []
    warnings: list[str] = []
    rel_files = _audit_snapshot_tree(root, ratchet, blockers, warnings)
    if not skip_oss_subgates and rel_files:
        _run_secret_subgate(root, rel_files, False, None, blockers, snapshot_mode=True)
        _run_lychee_subgate(root, rel_files, blockers)
    if check_rust_dag_flag:
        blockers.extend(check_rust_module_dag(root, domain_depth=rust_dag_depth))
    test_result = run_test_command(root, cmd, timeout_sec) if cmd else None
    if test_result and test_result["exit_code"] != 0:
        blockers.append(f"Verification command failed (`exit={test_result['exit_code']}`).")
    elif test_result and test_result["has_skipped_tests"]:
        blockers.append("Verification exited 0 but contains SKIPPED/IGNORED tests — fake-green skips are blocked.")
    code_count = sum(1 for p in rel_files if Path(p).suffix.lower() in CODE_EXTS)
    overall = "BLOCKED" if blockers else ("PASS_WITH_WARNINGS" if warnings else "PASS")
    return {
        "root": str(root), "head_sha": head_sha, "mode": "snapshot",
        "overall": overall, "target_count": len(rel_files), "staged_count": 0,
        "substantive_code_files": code_count, "mechanical_code_files": 0,
        "unstaged_tracked_count": 0, "untracked_count": 0,
        "blockers": blockers, "warnings": warnings, "test_result": test_result,
    }


def _load_ratchet(ratchet_path: Path | None) -> dict[str, int]:
    if ratchet_path and ratchet_path.is_file():
        return json.loads(ratchet_path.read_text(encoding="utf-8"))
    return {}


def _check_staged_preconditions(
    is_staged_mode: bool, partially_staged: list[str], staged: list[str], cmd: str | None, check_rust_dag_flag: bool, blockers: list[str]
) -> None:
    if not is_staged_mode:
        return
    if partially_staged:
        blockers.append("Partially staged file(s) have unstaged edits: " + ", ".join(f"`{p}`" for p in partially_staged))
    if not (staged or cmd or check_rust_dag_flag):
        blockers.append("Nothing staged (`staged=0`) — stage candidate files with `git add` before running `pre_commit_gate.py`, or pass `--diff-range HEAD~1..HEAD`.")


def evaluate_gate(
    root: Path,
    cmd: str | None,
    timeout_sec: int,
    ratchet_path: Path | None = None,
    max_batch: int = 20,
    hard_max_batch: int = 30,
    strict_batch: bool = False,
    diff_range: str | None = None,
    skip_oss_subgates: bool = False,
    check_rust_dag_flag: bool = False,
    rust_dag_depth: int = 0,
    snapshot_mode: bool = False,
) -> dict[str, Any]:
    root = root.resolve()
    ratchet = _load_ratchet(ratchet_path)
    in_git = run_git(root, ["rev-parse", "--is-inside-work-tree"]).stdout.strip() == "true"
    if snapshot_mode or (not in_git and diff_range is None):
        return _evaluate_snapshot_gate(root, cmd, timeout_sec, ratchet, skip_oss_subgates, check_rust_dag_flag, rust_dag_depth, in_git)
    if not in_git:
        raise SystemExit(f"ERROR: `{root}` is not inside a Git working tree.")

    head_sha = run_git(root, ["rev-parse", "--short", "HEAD"]).stdout.strip() or "(initial-unborn-HEAD)"
    staged, unstaged_tracked, untracked, partially_staged = _parse_porcelain_z(root)
    blockers, warnings = [], []
    is_staged_mode = diff_range is None
    _check_staged_preconditions(is_staged_mode, partially_staged, staged, cmd, check_rust_dag_flag, blockers)

    diff_items, diff_args, base_rev, head_rev = _resolve_diff_targets(root, head_sha, staged, diff_range, blockers)
    test_lines_by_file, file_texts = _audit_diff_files(root, diff_items, is_staged_mode, head_rev, ratchet, blockers, warnings)
    substantive_count, mechanical_count = _audit_diff_suppressions_and_blast(
        root, diff_items, diff_args, base_rev, head_rev, test_lines_by_file, file_texts,
        warn_batch=max_batch, hard_batch=(max_batch if strict_batch else hard_max_batch),
        blockers=blockers, warnings=warnings,
    )
    if not skip_oss_subgates and diff_items:
        _run_hard_oss_subgates(root, [p for k, p, _ in diff_items if k != "D"], any(k in ("D", "R") for k, _, _ in diff_items), is_staged_mode, diff_range, blockers)
    if check_rust_dag_flag:
        blockers.extend(check_rust_module_dag(root, domain_depth=rust_dag_depth))

    _append_governance_warnings(root, [p for _, p, _ in diff_items] or (unstaged_tracked + untracked), unstaged_tracked, warnings)
    test_result = _execute_frozen_tree_cmd(root, cmd, timeout_sec, blockers) if cmd else None
    overall = "BLOCKED" if blockers else ("PASS_WITH_WARNINGS" if warnings else "PASS")
    return {
        "root": str(root), "head_sha": head_sha, "mode": f"diff-range({diff_range})" if diff_range else "staged",
        "overall": overall, "target_count": len(diff_items), "staged_count": len(staged),
        "substantive_code_files": substantive_count, "mechanical_code_files": mechanical_count,
        "unstaged_tracked_count": len(unstaged_tracked), "untracked_count": len(untracked),
        "blockers": blockers, "warnings": warnings, "test_result": test_result,
    }


def _print_markdown_report(rep: dict[str, Any]) -> None:
    print(f"# AI Pre-Commit Guard: **{rep['overall']}** (`HEAD={rep['head_sha']}`, `mode={rep['mode']}`)")
    print(
        f"- **Targets**: `{rep['target_count']}` (Substantive Logic: `{rep['substantive_code_files']}`, Mechanical Rename/Import: `{rep['mechanical_code_files']}`) "
        f"| **Staged**: `{rep['staged_count']}` | **Unstaged Tracked**: `{rep['unstaged_tracked_count']}` | **Untracked**: `{rep['untracked_count']}`"
    )
    for b in rep["blockers"]:
        print(f"- [BLOCKER] {b}")
    for w in rep["warnings"]:
        print(f"- [WARN] {w}")
    tr = rep["test_result"]
    if tr:
        print(f"\n## Verification: **{tr['verdict']}** (`exit={tr['exit_code']}`)")
        if tr["output_tail"]:
            print(f"```text\n{tr['output_tail']}\n```")


def main() -> int:
    parser = argparse.ArgumentParser(description="AI-specific Git pre-commit, commit-range & frozen-tree hard guard.")
    parser.add_argument("--root", default=".", help="Git repository root")
    parser.add_argument("--diff-range", help="Optional Git revision range (e.g. `HEAD~1..HEAD`) for post-commit Tier-2 Pro Grader audits")
    parser.add_argument("--snapshot", action="store_true", help="Full-tree snapshot audit (works in gitless Docker/archive directories)")
    parser.add_argument("--cmd", help="Optional verification/test command to run under SHA-256 Frozen-Tree check")
    parser.add_argument("--timeout", type=int, default=180)
    parser.add_argument("--ratchet", help="Optional legacy file line-cap ratchet JSON")
    parser.add_argument("--max-batch", type=int, default=20, help="Substantive logic-modified file warning threshold (default 20)")
    parser.add_argument("--hard-max-batch", type=int, default=30, help="Substantive logic-modified file hard-blocker threshold (default 30)")
    parser.add_argument("--strict-batch", action="store_true", help="Escalate `--max-batch` directly to hard blocker")
    parser.add_argument("--skip-oss-subgates", action="store_true", help="Skip embedded `gitleaks`/`lychee` calls when `lefthook` already runs them in parallel")
    parser.add_argument("--check-rust-dag", action="store_true", help="Run compiler-semantic Rust module cycle check via `cargo-modules` DOT output")
    parser.add_argument("--rust-dag-depth", type=int, default=0, help="Optional module depth collapse for `--check-rust-dag` (0 = full module graph)")
    parser.add_argument("--format", choices=("md", "json"), default="md")
    args = parser.parse_args()

    rep = evaluate_gate(
        Path(args.root), args.cmd, args.timeout, Path(args.ratchet) if args.ratchet else None,
        max_batch=args.max_batch, hard_max_batch=args.hard_max_batch, strict_batch=args.strict_batch,
        diff_range=args.diff_range, skip_oss_subgates=args.skip_oss_subgates,
        check_rust_dag_flag=args.check_rust_dag, rust_dag_depth=args.rust_dag_depth,
        snapshot_mode=args.snapshot,
    )
    if args.format == "json":
        print(json.dumps(rep, ensure_ascii=False, indent=2))
    else:
        _print_markdown_report(rep)
    return 1 if rep["overall"] == "BLOCKED" else 0


if __name__ == "__main__":
    raise SystemExit(main())
