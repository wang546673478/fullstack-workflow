---
name: fullstack-workflow
description: Orchestrates end-to-end Vibe Coding full-stack delivery, risk-tiered execution (Tier 0–2 independent Pro-model review), self-verifying OSS hard guardrails (`--verify-ready` content-verified auto-install, nesting<=4 & calibrated cognitive<=20/30 hard blockers, `-F dead_code`, `gitleaks`, `ls-lint`, `dependency-cruiser`, `cargo-modules`, `tach`, `lychee --offline`), substantive atomic compile batches, bidirectional SSOT truth backflow, two-layer memory governance (`vision.md` + Rule-of-2 `AGENTS.md` pruning), legacy rescue, and `engineering-manifest.json` coexistence or clean decommission across all 9 specialist skills. Use when building or auditing a full-stack product, adding code guardrails/gates, rescuing or retiring `engineering-workflow` in a repo, or asking which Vibe Coding skill to use.
---

# Full-Stack Vibe Coding Orchestrator (全栈立项—骨架—验收—部署—演进总控流水线)

Do **not** cram product design, frontend pages, database tables, backend endpoints, testing, and deployment into one sprint. This orchestrator routes each phase to its specialist skill (`project-kickoff`, `frontend-skeleton`, `database-design`, `backend-skeleton`, `testing-and-acceptance`, `security-audit`, `deployment-and-ops`, `git-workflow`, `debugging-and-evolution`) under **100% hard, non-bypassable OSS guardrails**. Explain trade-offs in **plain language** so product owners retain final authority (*AI is an execution partner, never an auto-pilot boss*).

## 1. Routing & Step-0 Self-Verifying Pre-Flight

- **Skill discovery (`Ep04`)**: When asked which Skill fits or clashes with `AGENTS.md`, inspect installed skills + `AGENTS.md` and explain triggers first.
- **Single-layer task / standalone script**: Load **only** that specialist skill—or build a standalone CLI/script directly if no web/DB is needed.
- **New full-stack product**: Run the **5-Phase Greenfield Pipeline** below, updating `docs/progress.md` ([references/integration-and-governance.md](references/integration-and-governance.md)).
- **Entering or auditing any repo (Step-0 Pre-Flight — Mandatory)**:
  1. Run [scripts/scan_repo_context.py](scripts/scan_repo_context.py) (`python ~/.agents/skills/fullstack-workflow/scripts/scan_repo_context.py --root . --verify-ready`), then read `docs/vision.md`, root + nested `**/AGENTS.md`, and `docs/progress.md`.
  2. **Concurrent-Session Brake**: If `scan_repo_context.py` flags `.git/index.lock`, `<10m` dirty files, or `MM`/`RM` partial staging, **STOP** and verify no sibling session is editing the same worktree.
  3. **Zero-Excuse OSS Auto-Install Gate (`--verify-ready` MUST exit `0`)**: If `--verify-ready` exits `1` (missing CLI, missing/hollow/downgraded config, or invalid `.git/hooks/pre-commit`), **auto-install and wire templates from [references/oss-guardrail-configs.md](references/oss-guardrail-configs.md) until `--verify-ready` exits `0` BEFORE editing business code**—never downgrade `error`/`-F` to `warn`/`-W` or write custom regex linters.
  4. **`engineering-manifest.json`**: Follow **Mode A (7-Rule Bridge)** or **Mode B (4-Step Clean Decommission)** in [references/integration-and-governance.md](references/integration-and-governance.md).

## 2. Risk-Tiered Execution, Hard OSS Guardrails & Truth Backflow

- **Tier 0 — Surgical Fix** (`≤3` files, no schema/auth/contract/money impact): Edit directly (cleaning any touched file's violations), pass staged hooks, report.
- **Tier 1 — Standard Slice**: Track `Baseline → Spec → Plan → Task → Evidence` in **one** Stage SSOT (`docs/stages/stage-N-ssot.md`).
- **Tier 2 — High-Risk Change** (money/billing/stock, auth/RBAC, live DB migrations, large refactors, prod release): Spawn an **Independent Grader Subagent** (`invoke_subagent` with **`Model: "pro"`**—never fast-model `inherit` self-grading), feeding *only* Spec + `docs/vision.md` + `git diff` + touched files, and requiring real exit codes from `scan_repo_context.py --verify-ready`, `pre_commit_gate.py --diff-range`, and full OSS gates.
- **Substantive Atomic Batch Cap**: Limit substantive logic edits to **1 domain (`≤20` target, `21–30` warn, `>30` hard-blocked)** per compile-green commit; pure `git mv` renames and multi-line `import`/`use` caller syncs are auto-exempted.
- **Bidirectional Truth Backflow & Verified Doc Links**: Keep one living doc per domain with a bottom `Correction Log`. Sync Stage SSOT changes upward to top-level master SSOTs in the same commit, write all existing repo paths in `**/AGENTS.md` and active SSOTs as relative links `[name](path)` (never `path:line`), and enforce `lychee --offline` (`lychee.toml`).
- **Calibrated Nesting-First Hygiene & Anti-Gaming ([references/oss-guardrail-configs.md](references/oss-guardrail-configs.md))**:
  - **No 500L File / 150L Function Death Caps**: Whole files `≤800L` are free (`801–1200L` notice, `>1200L` hard cap). Hard-block on **Control-Flow Nesting `>4`** (`Oxlint: 4`, `Ruff PLR1702` with `preview = true`, `Clippy excessive-nesting-threshold = 6` accounting for `impl`+`fn`) and **Cognitive Complexity `>20`** (`.tsx` JSX views & Rust serial `.await?` transactions **`>30`**).
  - **Zero Suppression & Zero Shells**: Enforce Rust `-F dead_code -F unused_imports`, `ruff --ignore-noqa`, `knip`, Biome `noBarrelFile` (exempting only `components/{ui,common}` & `layouts` `index.ts`), symmetric `.ls-lint.yml` regex directory whitelists, whole-repo `jscpd .`, `depcruise` / `cargo-modules` DOT / `tach` module DAGs, and `pre_commit_gate.py`.
- **Two-Layer Memory**: Layer 1 `docs/vision.md` (`≤40L` immutable product redlines); Layer 2 `AGENTS.md` pruned by **Rule-of-≥2** recurring evidence.

## 3. The 5-Phase Greenfield Pipeline

1. **Phase 0 (`project-kickoff`)**: English `kebab-case` folder, zero code; lock `docs/project-charter.md` + `docs/vision.md` (`lychee --offline` green) → `git commit`.
2. **Phase 1 (`frontend-skeleton`)**: Workspace layout + frontend OSS hard gates; bootstrap `tokens.css`, UI lib, `AppShell`, `services/http`, commit skeleton, then build v1 UI flows on typed mocks (`knip`/`depcruise`/`biome`/`oxlint` green) → `git commit`.
3. **Phase 2 (`database-design`)**: Derive entities from Charter + UI flows; verify 3NF + snapshots, money/index/`BIGINT→string` rules; fresh DB migrates & seeds twice cleanly → `git commit`.
4. **Phase 3 (`backend-skeleton`)**: Lock `docs/backend-architecture.md`, build 4 foundation lines, pass 7-Step Acceptance → `docs/backend-ssot.md`, `--verify-ready` exits `0`, finalize `AGENTS.md` → `git commit`.
5. **Phase 4 & 5 (Delivery, Launch & Evolution)**: Execute `docs/stages/stage-1-ssot.md` one sub-stage per stop + Pilot Cutover Checklist → pre-launch `testing-and-acceptance` + `security-audit` + `deployment-and-ops`; route live iterations/incidents to `git-workflow` & `debugging-and-evolution`.

## 4. Full-Stack Legacy Triage Order (三端全乱老项目急救顺序)

1. **Step T1 — Backup, Freeze & Mount Hard OSS Gates**: Back up live DB, capture `docs/vision.md` + lean `AGENTS.md`, auto-install OSS guardrails until `scan_repo_context.py --verify-ready` exits `0`, and mount staged `lefthook.yml` + `pre_commit_gate.py`.
2. **Step T2 — Stabilize Backend Shell (`backend-skeleton` Retrofit B1)**: Fix boot commands, `/health`, `request_id` logs, and global error boundary without breaking external JSON shapes → `git commit`.
3. **Step T3 — Expand-and-Contract DB (`database-design` Retrofit)**: Snapshot baseline DDL, add indexes/columns additively, backfill safely → `git commit`.
4. **Step T4 — Frontend Skeleton & Per-Domain Cutover (`frontend-skeleton` Retrofit)**: Land `tokens.css`, `AppShell`, and `services/` adapters wired to `≥1` live page, then cut over **1 domain end-to-end per compile-green commit**.
