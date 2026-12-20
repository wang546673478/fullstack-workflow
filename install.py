#!/usr/bin/env python3
"""Cross-platform installer for Vibe Coding Skills Suite.

Installs all 10 skills into ~/.agents/skills (default: Antigravity / Claude Code / Cursor / Windsurf)
or ~/.codex/skills (when --target codex or --all is passed).
"""
from __future__ import annotations

import argparse
import shutil
from pathlib import Path

SKILLS = [
    "fullstack-workflow",
    "project-kickoff",
    "frontend-skeleton",
    "database-design",
    "backend-skeleton",
    "testing-and-acceptance",
    "security-audit",
    "deployment-and-ops",
    "git-workflow",
    "debugging-and-evolution",
]


def install_to(repo_skills_dir: Path, dest_root: Path) -> None:
    dest_root.mkdir(parents=True, exist_ok=True)
    for name in SKILLS:
        src = repo_skills_dir / name
        dst = dest_root / name
        if dst.exists():
            shutil.rmtree(dst)
        shutil.copytree(
            src,
            dst,
            ignore=shutil.ignore_patterns("__pycache__", "*.pyc", ".DS_Store"),
        )
    print(f"[OK] Installed {len(SKILLS)} skills -> {dest_root}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Install Vibe Coding 10-Skill Suite globally.")
    parser.add_argument(
        "--target",
        choices=("agents", "codex", "all"),
        default="agents",
        help="Install to ~/.agents/skills (default), ~/.codex/skills, or both (all).",
    )
    parser.add_argument("--dest", help="Custom destination skills directory (overrides --target).")
    args = parser.parse_args()

    repo_root = Path(__file__).resolve().parent
    repo_skills_dir = repo_root / "skills"
    if not repo_skills_dir.is_dir():
        raise SystemExit(f"ERROR: skills/ directory not found in {repo_root}")

    home = Path.home()
    if args.dest:
        install_to(repo_skills_dir, Path(args.dest).expanduser().resolve())
        return 0

    if args.target in ("agents", "all"):
        install_to(repo_skills_dir, home / ".agents" / "skills")
    if args.target in ("codex", "all"):
        install_to(repo_skills_dir, home / ".codex" / "skills")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
