---
name: git-workflow
description: Governs beginner-friendly AI Git savepoints, pre-init .gitignore & private IP/doc isolation (dev-docs/), stage-verified commits & safe remote pushes, mid-feature urgent production hotfix branching/worktrees, and a 4-gate post-release rollback vs. fix-forward decision tree. Use when initializing Git, committing/pushing/rolling back AI changes, handling urgent live bugs while a new feature is half-built, or when the user mentions "Git存档/回滚", "线上急修/热修", or "新版本翻车退回上一版还是接着修".
---

# AI Git Workflow, Hotfix Isolation & Safe Rollback (Git 后悔药防线、急修分流与四门回退决策)

Treat Git commits as **verified boss-fight savepoints**—never auto-commit broken/sprawling edits, never paste GitHub/Gitee passwords or tokens into chat, and remember the golden production rule: **"Rolling back Git only swaps code; the database and external side-effects do NOT roll back with it."**

## 1. Initialization, IP Protection & Daily AI Git Sequences (`Ep11`, `Ep22`)

1. **Pre-Init `.gitignore` & High-Value IP Isolation**:
   - Audit `.gitignore` **before the very first commit** (adding `.gitignore` later does NOT purge files already in Git history!). Exclude `.env*` (keep `.env.example`), local `.db`/uploads/logs, dependencies, and **`dev-docs/`**.
   - Keep private business plans, unit-economics, real client cases, and internal audit ledgers in `.gitignore`-excluded `dev-docs/` (or initialize a separate local-only Git repo inside `dev-docs/` if version history is wanted).
2. **Three Non-Negotiable Daily Sequences**:
   - **Commit (`Report → Hard OSS Gate → Selective Commit`)**: Finish sub-stage (keeping substantive logic refactors within single-domain `≤15–20` substantive-file atomic compile batches; pure `git mv` renames and caller `import`/`use` path syncs are auto-exempted) → stop *before* committing → report against Stage SSOT (`done, exact files, omissions/extras, test evidence`) → run OSS staged hard hooks (`lefthook` whole-file `{staged_files}` with `gitleaks protect --staged`, `lychee --offline`, `ls-lint`, nesting `≤4` & cognitive complexity `≤20` at `ERROR`/`-F` level, `knip`/`-F dead_code`/`ruff --ignore-noqa`, `depcruise`/`cargo-modules`/`tach`, `jscpd`, `ast-grep`) AND [scripts/pre_commit_gate.py](scripts/pre_commit_gate.py) (`python ~/.agents/skills/git-workflow/scripts/pre_commit_gate.py --root .`, blocking AI-only failure modes: staged `.env*`/keys/`dev-docs/`/`*.before-*` snapshots, partial-file `MM`/`RM` drift, `skipped` fake passes, post-test frozen-tree mutations, `*_part1` mechanical splits, 0-line empty code files, zero-definition re-export forwarding shells regardless of line count, crate- AND item-level `#[allow(dead_code)]` + inline `biome-ignore`/`@ts-ignore`/`# noqa` suppressions, `>1200L` god files while keeping `≤800L` warning-free, mandatory `gitleaks`/`lychee` execution, and substantive blast-radius warnings; if `engineering-manifest.json` is active, also run `check_project.py --mode commit`) → user approves → stage **only relevant files**. For high-velocity AI repos with heavy CI, batch coherent commits instead of triggering full cross-platform CI on every micro-edit.
   - **Push & Multi-Worktree Closeout (`Audit → Re-Verify Remote → Push`)**: Default remotes to **Private & completely empty** (no auto-README conflict). Before pushing or closing a milestone, run a read-only inventory across **all active branches and `git worktree list`** (preventing stranded fixes in sibling worktrees), distinguish `local HEAD vs. release Tag vs. live running version`, re-check remote branch SHA right before push, verify zero secrets/`dev-docs/`, and wait for explicit user confirmation.
   - **Local Rollback (`Audit Drift → Compare Commits → Minimum-Loss Plan`)**: Never run `git reset --hard` / `restore` blindly. List recent commits, pinpoint where code drifted from SSOT, check if single-file surgical restore suffices, explain what unsaved work would be lost, and confirm first. Seal every live production release with an annotated **Git Tag**.

## 2. Mid-Feature Urgent Production Hotfix Protocol (`Ep60`)

When a new feature is half-built locally and live production breaks (pause active money/data bleeding on prod first! Prompts in [references/git-hotfix-and-rollback-prompts.md](references/git-hotfix-and-rollback-prompts.md)):
1. **Save WIP & Pin Live Base**: Commit tracked + untracked WIP cleanly onto your **feature branch** (never fix inside half-built feature code!). Check deploy logs + Git Tags to confirm the exact live Prod Tag.
2. **Cut Isolated Hotfix Line & Isolate Runtime**: Branch off the live Prod Tag (`git checkout -b hotfix/...` or a sibling **`git worktree`** folder if dependencies/dev servers conflict). **Verify runtime isolation**: ensure `.env`, container configs, and CLI flags point to **test DB / payment / SMS mocks**, never live Prod!
3. **Two Anti-Smuggling Release Gates**: Diff against hotfix base + check `git status` untracked files (zero feature leftovers!), clear stale build caches, align Commit SHA ↔ tested build ↔ deployed artifact, deploy, verify, and **re-enable any paused switches/crons**.
4. **Sync Fix *Effect* Back to Feature Branch**: Never copy-paste hotfix files over refactored feature files! Merge if untouched, or port equivalent logic if refactored. **Check business-rule clashes** even when Git reports zero code conflicts (e.g., hotfix added strict required field while new feature saves incomplete drafts), then retest bug + new feature + shared neighbors.

## 3. Post-Release Crash: Rollback vs. Fix-Forward 4-Gate Tree (`Ep62`)

Never click "1-Click Rollback" blind or SSH-patch live servers ([references/git-hotfix-and-rollback-prompts.md](references/git-hotfix-and-rollback-prompts.md)):
1. **Brake & Read-Only Blast Audit**: Halt rollout; pause background crons/queues/switches if wrong charges or data corruption continue (hiding a UI button does NOT stop crons!). Audit live frontend vs. backend versions, env vars, partial DB migrations, and external calls read-only.
2. **Check 4 Rollback Security Gates** (*Any RED = Do NOT hard-rollback!*):
   - **Gate 1 (Artifact & Client Lockstep)**: Is the exact prior build artifact retained? Can split frontend/backend align, and does old backend tolerate un-recallable iOS/Android App or cached Mini-Program requests?
   - **Gate 2 (Env Snapshot Behavior)**: Does the platform keep latest env vars (breaks renamed vars) or restore old env snapshots (breaks rotated DB/API keys)?
   - **Gate 3 (DB Schema & Newly Written User Data — Most Critical!)**: Safe *only* if new columns are nullable or have **DB-level defaults** and caches/queues hold no new-only formats. **NEVER overwrite a Prod DB containing post-release real user orders with a pre-release backup!**
   - **Gate 4 (External Side-Effects & Old CVEs)**: Will old crons double-charge/re-SMS users, or re-expose a patched critical vulnerability?
3. **Pick the Right Path**:
   - **Path 1 (Direct Rollback)**: Core broken + **All 4 Gates GREEN**.
   - **Path 2 (Local Kill-Switch + Fix-Forward)**: Only isolated edge feature broken.
   - **Path 3 (Urgent Fix-Forward)**: Core broken + **Any Gate RED** + no active data/money corruption.
   - **Path 4 (Emergency Maintenance Page + Stop Workers + Fix-Forward)**: **Any Gate RED** + active money/data bleeding that cannot be locally isolated.
4. **Post-Mortem Reconciliation**: Reconcile fault-window orders/payments/SMS via read-only SQL first (backup before approved data repair), fix root cause on a clean dev branch, and enforce Expand-and-Contract DB migrations + release Tags going forward.
