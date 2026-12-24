---
name: git-workflow
description: Governs beginner-friendly AI Git savepoints, pre-init .gitignore & private IP/doc isolation (dev-docs/), dual-mode delegation (Interactive per-stage approval vs. Locked-SSOT Takeover with strict <=20 single-domain atomic commits & hard push gate), mid-feature urgent production hotfix worktrees, and a 4-gate post-release rollback vs. fix-forward decision tree. Use when initializing Git, committing/pushing/rolling back AI changes, handling urgent live bugs while a new feature is half-built, or when the user mentions "Git存档/回滚", "线上急修/热修", or "新版本翻车退回上一版还是接着修".
---

# AI Git Workflow, Dual-Mode Delegation & Safe Rollback (Git 存档防线、双模委托、急修分流与四门回退决策)

Treat Git commits as **verified single-domain savepoints**—never auto-commit sprawling multi-domain edits, never paste tokens into chat, and remember: **"Rolling back Git only swaps code; the database and external side-effects do NOT roll back with it."**

## 1. Initialization, IP Isolation & Dual-Mode Commit Sequences (`Ep11`, `Ep22`)

1. **Pre-Init `.gitignore` & IP Isolation**: Audit `.gitignore` **before the first commit**—exclude `.env*` (keep `.env.example`), local `.db`/uploads/logs, dependencies, `.complexipy_cache/`, `.ruff_cache/`, and **`dev-docs/`**.
2. **Strict Single-Domain Atomic Commits (`<=20` Substantive Files Hard Cap)**:
   - Every commit touches **1 business domain (`<=20` substantive logic files hard-blocked via `--strict-batch`; pure `git mv` renames and multi-line `import`/`use` caller syncs auto-exempted)**.
   - Stage only relevant candidate files (`git add <paths>`) and pass the immutable Control-Plane gate (`run_guardrails.py --staged`, invoking [scripts/pre_commit_gate.py](scripts/pre_commit_gate.py) to block `staged=0` empty runs, `MM`/`RM` drift, range-scoped secrets, broken `lychee --offline` links, non-zero `skipped`/`ignored` tests, post-test frozen-tree mutations, `*[-_]part1`/`*[-_]remaining`/`*[-_]supplement` splits, 0-line files, zero-definition forwarding shells, inline suppressions, `>1200L` prod files, and `>1500L` mega test files).
3. **Dual-Mode Human Authority (Interactive vs. Delegated Takeover)**:
   - **Interactive Mode (Default)**: Stop *before* `git commit`, report against Stage SSOT (`done, exact staged files, gate & test exit codes`), and commit after user approval.
   - **Delegated Takeover Mode** (when user approves a locked Stage SSOT and explicitly delegates *"接手/按方案执行"*): Auto-commit compile-green single-domain (`<=20`-file) checkpoints locally, **HARD-STOPPING immediately** on any Spec conflict, any threshold/rule tension (never add `per-file-ignores` or narrow globs!), or **before any `git push` / `main` merge / tag**.
4. **Push, Closeout & Local Rollback**: Default remotes to **Private**. Before pushing, pass full `run_guardrails.py --root .`, audit `git worktree list`, verify zero secrets/`dev-docs/`, and obtain explicit user approval. Never run `git reset --hard` blindly without explaining exact unsaved work loss first.

## 2. Mid-Feature Urgent Production Hotfix Protocol (`Ep60`)

When a new feature is half-built locally and live production breaks (pause active money/data bleeding first! Prompts in [references/git-hotfix-and-rollback-prompts.md](references/git-hotfix-and-rollback-prompts.md)):
1. **Save WIP & Pin Live Base**: Commit WIP onto your **feature branch**; confirm the exact live Prod Tag.
2. **Cut Isolated Hotfix Worktree**: Branch off the live Prod Tag (`git worktree` / `hotfix/...`). Point `.env` strictly to **test DB / payment / SMS mocks**, never live Prod!
3. **Two Anti-Smuggling Gates**: Diff against hotfix base + `git status` (zero feature leftovers), align Commit SHA ↔ tested build ↔ deployed artifact, deploy, verify, and re-enable paused crons/switches.
4. **Sync Fix *Effect* Back to Feature Branch**: Merge or port equivalent logic, audit **business-rule clashes** even when Git reports 0 conflicts, and retest bug + new feature + shared neighbors.

## 3. Post-Release Crash: Rollback vs. Fix-Forward 4-Gate Tree (`Ep62`)

Never click "1-Click Rollback" blind or SSH-patch live servers ([references/git-hotfix-and-rollback-prompts.md](references/git-hotfix-and-rollback-prompts.md)):
1. **Brake & Read-Only Blast Audit**: Halt rollout; pause crons/switches if wrong charges or corruption continue; audit live versions, env vars, DB migrations, and external calls read-only.
2. **Check 4 Rollback Security Gates** (*Any RED = Do NOT hard-rollback!*): **Gate 1** (prior build retained & client lockstep), **Gate 2** (env var snapshot compatibility), **Gate 3** (DB schema backward-compatible & **NEVER overwrite a Prod DB containing post-release real user orders with a pre-release backup!**), **Gate 4** (no cron double-charge/re-SMS or re-exposed critical CVE).
3. **Pick Path & Reconcile**: **Path 1** (All 4 GREEN → Direct Rollback); **Path 2** (Edge broken → Kill-Switch + Fix-Forward); **Path 3** (Any Gate RED, no active corruption → Urgent Fix-Forward); **Path 4** (Any Gate RED + active bleeding → Maintenance Page + Stop Workers + Fix-Forward). Reconcile fault-window ledgers via read-only SQL first, fix on clean branch, and seal release Tags.
