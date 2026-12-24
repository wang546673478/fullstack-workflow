#!/usr/bin/env python3
"""Zero-token local transcript & guardrail friction harvester for fullstack-workflow evolution.

Scans recent local agent conversation transcripts (`~/.gemini/antigravity/brain/*/.system_generated/logs/transcript.jsonl`)
read-only across the past N days, extracting concrete guardrail signals WITHOUT spending 1 LLM token:
1. `[BLOCKER]` / `[WARN]` hits emitted by `pre_commit_gate.py` or `scan_repo_context.py --verify-ready`.
2. User pushback / false-positive corrections (e.g., "误杀", "误报", "太严", "卡死", "绕过", "false positive").
3. Repeated OSS linter friction (`noBarrelFile`, `noExcessiveCognitiveComplexity`, `excessive_nesting`, `PLR1702`, `lychee`, `ls-lint`, `depcruise`).

Applies the **Rule-of->=2** filter: highlights recurring patterns (`count >= 2` across sessions) so weekly
scheduled evolution runs propose only evidence-backed, ratchet-tested improvements—never speculative bloat.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import time
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

BLOCKER_LINE_RE = re.compile(r"(?m)^-\s*\[BLOCKER\]\s*([A-Z`][^\n\r{]{10,140})")
USER_FRICTION_RE = re.compile(
    r"(误杀|误报|假阳性|假红灯|钻空子|绕过|漏检|漏判|太慢|卡死|死锁|冲突|false[- ]positive|bypass)",
    re.I,
)
OSS_RULE_TOKENS = (
    "noBarrelFile",
    "noReExportAll",
    "noExcessiveCognitiveComplexity",
    "max-depth",
    "excessive_nesting",
    "cognitive_complexity",
    "dead_code",
    "PLR1702",
    "complexipy",
    "cargo-modules",
    "depcruise",
    "ls-lint",
    "lychee",
    "jscpd",
    "knip",
    "gitleaks",
)
PATH_REDACT_RE = re.compile(r"[A-Za-z]:\\[^\s\"'`)\]]+|/(?:Users|home)/[^\s\"'`)\]]+")


def _redact_snippet(text: str) -> str:
    clean = PATH_REDACT_RE.sub("<PATH>", text)
    return " ".join(clean.split())[:180]


def _normalize_blocker_category(msg: str) -> str:
    s = PATH_REDACT_RE.sub("<PATH>", msg)
    s = re.sub(r"`[^`]+`", "`<ITEM>`", s)
    s = re.sub(r"\b\d+\b", "N", s)
    return s.strip()[:110]


def _default_brain_dir() -> Path:
    if os.name == "nt":
        cand = Path.home() / ".gemini" / "antigravity" / "brain"
        if cand.is_dir():
            return cand
    return Path.home() / ".gemini" / "antigravity" / "brain"


def _iter_recent_transcripts(brain_dir: Path, days: int) -> list[Path]:
    if not brain_dir.is_dir():
        return []
    cutoff = time.time() - (days * 86400)
    found: list[tuple[float, Path]] = []
    for conv_dir in brain_dir.iterdir():
        tf = conv_dir / ".system_generated" / "logs" / "transcript.jsonl"
        if not tf.is_file():
            continue
        mtime = tf.stat().st_mtime
        if mtime >= cutoff:
            found.append((mtime, tf))
    return [p for _, p in sorted(found, reverse=True)]


def _ingest_transcript_record(
    cid: str,
    rec: dict[str, Any],
    blocker_sessions: dict[str, set[str]],
    blocker_hits: Counter[str],
    rule_mentions: Counter[str],
    user_signals: list[dict[str, str]],
) -> None:
    content = str(rec.get("content") or "")
    if not content:
        return
    for bm in BLOCKER_LINE_RE.findall(content):
        if "{b}" in bm:
            continue
        cat = _normalize_blocker_category(bm)
        blocker_hits[cat] += 1
        blocker_sessions[cat].add(cid)
    for tok in OSS_RULE_TOKENS:
        if tok in content:
            rule_mentions[tok] += 1
    if str(rec.get("source") or "") == "USER_EXPLICIT" and len(user_signals) < 25 and USER_FRICTION_RE.search(content):
        user_signals.append({"conversation": cid[:8], "snippet": _redact_snippet(content)})


def _scan_single_transcript(
    tf: Path,
    blocker_sessions: dict[str, set[str]],
    blocker_hits: Counter[str],
    rule_mentions: Counter[str],
    user_signals: list[dict[str, str]],
) -> None:
    cid = tf.parent.parent.parent.name
    lines = tf.read_text(encoding="utf-8", errors="ignore").splitlines() if tf.is_file() else []
    for raw_ln in lines:
        if not raw_ln.lstrip().startswith("{"):
            continue
        try:
            rec = json.loads(raw_ln)
        except json.JSONDecodeError:
            continue
        _ingest_transcript_record(cid, rec, blocker_sessions, blocker_hits, rule_mentions, user_signals)


def harvest_signals(brain_dir: Path, days: int = 7) -> dict[str, Any]:
    transcripts = _iter_recent_transcripts(brain_dir, days)
    blocker_sessions: dict[str, set[str]] = defaultdict(set)
    blocker_hits: Counter[str] = Counter()
    rule_mentions: Counter[str] = Counter()
    user_signals: list[dict[str, str]] = []

    for tf in transcripts:
        _scan_single_transcript(tf, blocker_sessions, blocker_hits, rule_mentions, user_signals)

    recurring_candidates = [
        {"pattern": pat, "total_hits": cnt, "distinct_sessions": len(blocker_sessions[pat])}
        for pat, cnt in blocker_hits.most_common(20)
        if len(blocker_sessions[pat]) >= 2 or cnt >= 3
    ]
    return {
        "window_days": days,
        "scanned_transcripts": len(transcripts),
        "rule_of_2_candidates": recurring_candidates,
        "top_blocker_patterns": [{"pattern": k, "hits": v, "sessions": len(blocker_sessions[k])} for k, v in blocker_hits.most_common(12)],
        "top_rule_mentions": dict(rule_mentions.most_common(12)),
        "user_friction_snippets": user_signals[:12],
    }


def format_markdown(rep: dict[str, Any]) -> str:
    lines = [
        f"# Fullstack-Workflow Evolution Signal Harvest (Last `{rep['window_days']}` Days)",
        "",
        f"- **Scanned Conversations**: `{rep['scanned_transcripts']}` | **Rule-of->=2 Actionable Candidates**: `{len(rep['rule_of_2_candidates'])}`",
        "",
        "## 1. Rule-of->=2 Recurring Guardrail Blockers (Candidates for Calibration or Script Hardening)",
    ]
    if rep["rule_of_2_candidates"]:
        for item in rep["rule_of_2_candidates"]:
            lines.append(f"- `{item['pattern']}` — **{item['total_hits']}** hits across **{item['distinct_sessions']}** sessions")
    else:
        lines.append("- None (zero recurring cross-session guardrail friction detected).")

    lines.extend(["", "## 2. User Feedback & Friction Snippets (Redacted)"])
    if rep["user_friction_snippets"]:
        for u in rep["user_friction_snippets"]:
            lines.append(f"- `[conv:{u['conversation']}]` {u['snippet']}")
    else:
        lines.append("- None.")

    lines.extend(["", "## 3. Top Guardrail Rule Mentions"])
    if rep["top_rule_mentions"]:
        lines.append("- " + ", ".join(f"`{k}` ({v})" for k, v in rep["top_rule_mentions"].items()))
    else:
        lines.append("- None.")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Zero-token transcript signal harvester for skill evolution.")
    parser.add_argument("--brain-dir", default=str(_default_brain_dir()), help="Antigravity brain logs root")
    parser.add_argument("--days", type=int, default=7, help="Lookback window in days (default: 7)")
    parser.add_argument("--format", choices=("md", "json"), default="md")
    args = parser.parse_args()
    rep = harvest_signals(Path(args.brain_dir), days=args.days)
    print(json.dumps(rep, ensure_ascii=False, indent=2) if args.format == "json" else format_markdown(rep))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
