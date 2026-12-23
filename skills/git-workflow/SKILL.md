---
name: git-workflow
description: Governs beginner-friendly AI Git savepoints, pre-init .gitignore & private IP/doc isolation (dev-docs/), stage-verified commits & safe remote pushes, mid-feature urgent production hotfix branching/worktrees, and a 4-gate post-release rollback vs. fix-forward decision tree. Use when initializing Git, committing/pushing/rolling back AI changes, handling urgent live bugs while a new feature is half-built, or when the user mentions "Git存档/回滚", "线上急修/热修", or "新版本翻车退回上一版还是接着修".
---

# AI Git Workflow, Hotfix Isolation & Safe Rollback (Git 后悔药防线、急修分流与四门回退决策)

Treat Git commits as **verified boss-fight savepoints**—never auto-commit broken/sprawling edits, never paste GitHub/Gitee passwords or tokens into chat, and remember the golden production rule: **"Rolling back Git only swaps code; the database and external side-effects do NOT roll back with it."**

## 1. Initialization, IP Protection & Daily AI Git Sequences (`Ep11`, `Ep22`)

1. **Pre-Init `.gitignore` & High-Value IP Isolation**:
   - Audit `.gitignore` **before the very first commit** (adding `.gitignore` later does NOT purge Git history!). Exclude `.env*` (keep `.env.example`), local `.db`/uploads/logs, dependencies, `.complexipy_cache/`, `.ruff_cache/`, and **`dev-docs/`** (keep private business plans/audit ledgers inside `dev-docs/`).
2. **Three Non-Negotiable Daily Sequences**:
   - **Commit (`Stage Candidates → Hard OSS Gate → Report → Commit`)**:
     1) Finish sub-stage within a single-domain substantive batch (`≤20` target, `>30` hard-blocked; pure `git mv` renames and multi-line `import`/`use` caller syncs are auto-exempted) and `git add` **only relevant candidate files** (exclude secrets, temp snapshots, `dev-docs/`).
     2) Run OSS staged hard hooks (`lefthook` + [scripts/pre_commit_gate.py](scripts/pre_commit_gate.py): `python ~/.agents/skills/git-workflow/scripts/pre_commit_gate.py --root .`—blocks `staged=0` empty runs, `MM`/`RM` partial staging, secrets, broken `lychee --offline` links, non-zero `skipped`/`ignored` tests, post-test frozen-tree mutations, `*[-_]part1`/`*[-_]remaining`/`*[-_]supplement` splits, 0-line files, zero-definition forwarding shells, multi-line `#[allow]`/`#[expect]`/`biome-ignore`/`@ts-ignore`/`oxlint-disable`/`# noqa` suppressions, and `>1200L` god files while leaving `≤800L` free).
     3) Stop *before* `git commit`, report against Stage SSOT (`done, exact staged files, omissions/extras, gate & test exit codes`), and commit only after user approval.
   - **Push & Multi-Worktree Closeout (`Audit → Re-Verify Remote → Push`)**: Default remotes to **Private & completely empty**. Before pushing, audit **all branches and `git worktree list`**, distinguish `local HEAD vs. release Tag vs. live version`, re-check remote SHA, verify zero secrets/`dev-docs/`, and get user approval.
   - **Local Rollback (`Audit Drift → Compare Commits → Minimum-Loss Plan`)**: Never run `git reset --hard` / `restore` blindly; explain exact drift and unsaved work loss first. Seal every production release with an annotated **Git Tag**.

## 2. Mid-Feature Urgent Production Hotfix Protocol (`Ep60`)

When a new feature is half-built locally and live production breaks (pause active money/data bleeding on prod first! Prompts in [references/git-hotfix-and-rollback-prompts.md](references/git-hotfix-and-rollback-prompts.md)):
1. **Save WIP & Pin Live Base**: Commit tracked + untracked WIP onto your **feature branch** (never fix inside half-built feature code!). Confirm the exact live Prod Tag.
2. **Cut Isolated Hotfix Line & Isolate Runtime**: Branch off the live Prod Tag (`git checkout -b hotfix/...` or a sibling **`git worktree`**). Verify `.env`, containers, and CLI flags point strictly to **test DB / payment / SMS mocks**, never live Prod!
3. **Two Anti-Smuggling Release Gates**: Diff against hotfix base + check `git status` (zero feature leftovers!), clear build caches, align Commit SHA ↔ tested build ↔ deployed artifact, deploy, verify, and **re-enable paused switches/crons**.
4. **Sync Fix *Effect* Back to Feature Branch**: Merge if untouched, or port equivalent logic if refactored. Check **business-rule clashes** even when Git reports zero code conflicts, then retest bug + new feature + shared neighbors.

## 3. Post-Release Crash: Rollback vs. Fix-Forward 4-Gate Tree (`Ep62`)

Never click "1-Click Rollback" blind or SSH-patch live servers ([references/git-hotfix-and-rollback-prompts.md](references/git-hotfix-and-rollback-prompts.md)):
1. **Brake & Read-Only Blast Audit**: Halt rollout; pause background crons/queues/switches if wrong charges or corruption continue. Audit live versions, env vars, DB migrations, and external calls read-only.
2. **Check 4 Rollback Security Gates** (*Any RED = Do NOT hard-rollback!*):
   - **Gate 1 (Artifact & Client Lockstep)**: Prior build retained? Can frontend/backend align with un-recallable App / cached Mini-Program clients?
   - **Gate 2 (Env Snapshot Behavior)**: Does rollback keep latest env vars (breaks renamed vars) or restore old snapshots (breaks rotated keys)?
   - **Gate 3 (DB Schema & Newly Written User Data — Most Critical!)**: Safe *only* if new columns are nullable or have **DB-level defaults** and queues/caches hold no new-only formats. **NEVER overwrite a Prod DB containing post-release real user orders with a pre-release backup!**
   - **Gate 4 (External Side-Effects & Old CVEs)**: Will old crons double-charge/re-SMS users, or re-expose a patched critical CVE?
3. **Pick the Right Path**: **Path 1 (Direct Rollback)** = Core broken + All 4 GREEN; **Path 2 (Local Kill-Switch + Fix-Forward)** = Isolated edge broken; **Path 3 (Urgent Fix-Forward)** = Core broken + Any Gate RED + no active corruption; **Path 4 (Maintenance Page + Stop Workers + Fix-Forward)** = Any Gate RED + active un-isolatable bleeding.
4. **Post-Mortem Reconciliation**: Reconcile fault-window orders/payments/SMS via read-only SQL first (backup before approved repair), fix root cause on a clean dev branch, and enforce Expand-and-Contract migrations + release Tags.
