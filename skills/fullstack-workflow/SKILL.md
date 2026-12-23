---
name: fullstack-workflow
description: Orchestrates end-to-end Vibe Coding full-stack delivery, risk-tiered execution (Tier 0–2 independent Pro-model review), deterministic OSS architectural/anti-gaming guardrails, atomic compile batches, bidirectional SSOT truth backflow, two-layer memory governance (vision.md + Rule-of-2 AGENTS.md pruning), legacy rescue, and engineering-manifest.json coexistence or clean decommission across all 9 specialist skills. Use when building or auditing a full-stack product, adding code guardrails/gates, rescuing or retiring engineering-workflow in a repo, or asking which Vibe Coding skill to use.
---

# Full-Stack Vibe Coding Orchestrator (全栈立项—骨架—验收—部署—演进总控流水线)

Do **not** cram product design, frontend pages, database tables, backend endpoints, testing, and deployment into one sprint. This lightweight orchestrator routes each phase to its dedicated specialist skill (`project-kickoff`, `frontend-skeleton`, `database-design`, `backend-skeleton`, `testing-and-acceptance`, `security-audit`, `deployment-and-ops`, `git-workflow`, `debugging-and-evolution`) and enforces cross-layer gates. Always explain architectural trade-offs and risks in **plain, non-jargon language** so non-technical product owners retain final decision authority (*AI is an execution partner, never an auto-pilot boss*).

## 1. Routing & Step-0 Entry Pre-Flight

- **Skill discovery / evaluation (`Ep04`)**: When the user asks *"我现在有哪些 Skill / 做这件事该用哪个 Skill / 这个外部 Skill 适不适合我项目、会不会跟 Agent 宪法冲突"*, inspect installed skills + the repo's `AGENTS.md` and give a clear compatibility & trigger explanation before executing.
- **Single-layer task** (e.g., *"只帮我建表"*, *"只验收后端骨架"*, *"只搭前端骨架"*): Load **only** that specialist skill to save context.
- **Standalone script / local automation** (Excel/file batching, simple cron script): Skip web/DB scaffolding entirely—build a clean standalone script.
- **New full-stack product from an idea or empty folder**: Execute the **5-Phase Greenfield Pipeline** below in strict order, updating `docs/progress.md` ([references/integration-and-governance.md](references/integration-and-governance.md)) and pausing at each Git checkpoint so fresh chat sessions resume seamlessly without guessing.
- **Resuming, auditing, or entering an unfamiliar repo (Step-0 Pre-Flight)**:
  1. Run [scripts/scan_repo_context.py](scripts/scan_repo_context.py) (`python ~/.agents/skills/fullstack-workflow/scripts/scan_repo_context.py --root .`) for a <0.4s read-only snapshot (worktree dirty/concurrent-edit alerts, nested configs, `docs/vision.md`, `engineering-manifest.json`, and ready vs. missing OSS guardrail CLIs), then read `docs/vision.md` (if present), `AGENTS.md`, and `docs/progress.md`.
  2. **Concurrent-Session & Dirty-Tree Brake**: If `scan_repo_context.py` flags `.git/index.lock`, `<10m` recent dirty edits, or `MM`/`RM` partial staging, **STOP and confirm** no sibling `/goal` session is mutating the same worktree before editing.
  3. **Toolchain Readiness Gate**: Before multi-file refactors or feature sprints, wire missing OSS guardrails per [references/oss-guardrail-configs.md](references/oss-guardrail-configs.md) (or invoke via `npx`/`uvx`)—**never** silently fall back to hand-written regex architecture scanners.
  4. **`engineering-manifest.json` Coexistence vs. Decommission**: If detected, obey **Mode A (7-Rule Compatibility Bridge)**—or, when the user chooses to retire `engineering-workflow`, execute **Mode B (4-Step Clean Decommission)** in [references/integration-and-governance.md](references/integration-and-governance.md).
- **Existing project where frontend + backend + DB are all chaotic**: Execute **Section 4 (Full-Stack Triage Order)**.

## 2. Risk-Tiered Execution, Anti-Gaming & Bidirectional Truth Backflow

Eliminate ceremony on small tasks while enforcing strict adversarial checks where bugs actually cost money:
- **Tier 0 — Trivial / Surgical Fix** (`≤3` files, zero schema/auth/API-contract/money impact): Zero extra stage docs, zero subagents—edit directly, run targeted test, report.
- **Tier 1 — Standard Feature / Module Slice**: Track `Baseline → Spec → Plan → Task → Evidence` inside **one** active Stage SSOT (`docs/stages/stage-N-ssot.md`), single agent + automated verification.
- **Tier 2 — High-Risk Change** (payments/billing/crypto/stock, auth/RBAC, live DB migrations, large architecture refactors, prod release): Mandatory **Writer-vs-Grader Independent Subagent Review** (`invoke_subagent` with **`Model: "pro"`**—**NEVER** rely on `Model: "inherit"` when the parent session runs on a fast/light model like Hydrogen/Flash; *never let a fast model grade a fast model*). Feed *only* active Spec + `git diff` + touched files (never writer self-justification), and require the Grader to **execute read-only gate commands and report real exit codes** before issuing `APPROVE`. Attribute instructions strictly (*direct user approval* vs. *subagent/coordinator proposal*).
- **Atomic Compile Batch Cap (防 `/goal` 大爆炸开胸)**: During refactors or directory moves, mutate/move **at most 1 business domain (`≤15–20` code files) per compile cycle**. Compile green (`cargo check` / `tsc` / tests) and align `git add` before touching the next domain—**never** run another `git mv` batch while the working tree fails to compile.
- **Bidirectional Controlled Truth Backflow (`双向受控回流`, No `-history.md` Bloat)**:
  1. *Runtime/Code → Doc*: Separate *repo-verified facts* from *target plans*; if code/runtime disproves a baseline doc, fix the doc immediately and append 1 row to its bottom `Correction Log` (if code violates a confirmed Spec, fix the code—never silently weaken the Spec).
  2. *Stage SSOT → Master Skeleton Upward Sync*: Whenever an approved decision in `docs/stages/stage-N-ssot.md` alters table counts/names, directory paths, or contracts in top-level master SSOTs (`docs/database-design-plan.md`, `docs/backend-ssot.md`, `docs/frontend-skeleton-plan.md`), **update the top-level master SSOT + its `Correction Log` in the same stage-closing commit** so `AGENTS.md` pointers never point to stale numbers.
- **OSS-First Guardrails, Live-Wiring Proof & Anti-Gaming Law (`不造轮子、短函数、浅嵌套、同批真接线、零空壳`)**: **Never reinvent custom regex parsers**—wire OSS tools per [references/oss-guardrail-configs.md](references/oss-guardrail-configs.md) (`lefthook`/`prek` `{staged_files}`, `gitleaks`, `Biome`/`Ruff`+`complexipy`/`Clippy`/`lizard` for `≤80L` / `depth≤3-4` / `cognitive≤15`, `jscpd` v5 clones, `ast-grep` whole-workspace AST rules, `knip` dead exports) plus `git-workflow`'s `pre_commit_gate.py`. Enforce **Same-Commit Live Wiring** (every new `layouts/`, `services/api/`, `ports.rs`, or `components/ui/` file must wire **≥1 real production caller in the same commit** and pass `knip` / `clippy -D dead_code`) and close all **5 Guardrail-Gaming Loopholes** in [references/integration-and-governance.md](references/integration-and-governance.md).
- **Two-Layer Memory Governance (防 `AGENTS.md` 越攒越废)**: Keep **Layer 1 (`docs/vision.md`, `≤40L`)** strictly for immutable product North-Star redlines; keep **Layer 2 (`AGENTS.md`)** lean via **Rule-of-≥2 Backtrack Pruning**—only add a pitfall after it recurs **≥2 times** with evidence, purging contradictory or stale branch rules immediately.

## 3. The 5-Phase Greenfield Pipeline (新建全栈项目标准顺序)

### Phase 0: Product Discovery & Charter → Read `project-kickoff`
- **Action**: Use an English `kebab-case` project folder, discuss user/problem/flows/non-goals **with zero code**, and lock `docs/project-charter.md` + `docs/vision.md` (`≤40L` immutable product invariants).
- **Gate**: v1 MVP scope, explicit non-goals, core user flows, and core business objects confirmed → `git commit` (`docs: add project charter and vision`).

### Phase 1: Repo Layout & Frontend Flows → Read `frontend-skeleton`
- **Action**: Establish clean workspace layout (`frontend/`, `backend/`, `docs/`, `docker-compose.yml`—see [references/integration-and-governance.md](references/integration-and-governance.md)). Bootstrap the Phase-1 frontend skeleton (`tokens.css`, UI library, `AppShell`, `services/http`), wire `AppShell` live, commit the skeleton, then shape v1's primary UI user flows against **typed service mocks** (`USE_MOCK=true`).
- **Gate**: User can click through primary UI flows smoothly; `knip` confirms zero unwired skeleton exports → `git commit`.

### Phase 2: Schema & Migrations from Real Flows → Read `database-design`
- **Action**: Reverse-engineer business objects and relationships from `docs/project-charter.md` + Phase-1 frontend screens. Verify 3NF + historical snapshots, money/status/index rules, and `BIGINT`→`string` JSON rules. Commit migrations + idempotent bootstrap/dev seeds and run DB smoke checks.
- **Gate**: Fresh DB migrates and seeds cleanly twice without error → `git commit`.

### Phase 3: Backend Skeleton, 7-Step Acceptance & Customized Constitution → Read `backend-skeleton`
- **Action**: Lock `docs/backend-architecture.md` (single opinionated framework), build **only** the 4 foundation lines, and pass the **7-Step Evidence-Based Verification** to produce `docs/backend-ssot.md`. Mount OSS staged guardrails (`lefthook.yml`) and finalize `AGENTS.md` / `GEMINI.md` / `CLAUDE.md` bound to real project paths ([references/integration-and-governance.md](references/integration-and-governance.md)).
- **Gate**: Verdict is `READY FOR BUSINESS MODULES` with zero blocking `UNVERIFIED` items → `git commit`.

### Phase 4: Stage Implementation SSOT, Vertical Slices & Launch Gates (`Ep21`)
- **Stage Implementation SSOT First**: Detail-plan **only the current active macro-stage** into `docs/stages/stage-1-ssot.md` (`Sub-stages → Steps`, DoD, verification method, explicit **Forbidden Zones**). Require **Chat-to-SSOT Writeback** for any requirement tweak, and halt for an **Impact Assessment** if any change touches foundation pillars (stack, folder layout, core DB tables, auth, payment).
- **One Sub-Stage at a Time & Pilot Cutover**: Execute **one sub-stage per stop** (respecting the `≤15–20` file Atomic Compile Batch Cap inside large sub-stages), report the 3-group drift check (`Done vs. Remaining`, `Exact files + omissions/extras`, `Verification evidence + next sub-stage`), sync upward to master SSOTs if stage decisions changed baseline numbers, and verify the first end-to-end slice against the **Mock-to-Live Cutover Checklist** before iterating remaining modules.
- **Pre-Launch Trio & Deployment**: Before going live, run `testing-and-acceptance` (closed-loop test + tombstone cleanup + 4-gate release verification) → `security-audit` (8-vector attacker audit + server 4-door check) → `deployment-and-ops` (prod deploy, Tag seal, routine ops).

### Phase 5: Post-Launch Live Iteration & Incident Routing (已上线项目加功能与救火)
- **Adding Features to a Live App (`Ep57`, `Ep58`)**: Reconcile docs vs. live code → write round-specific `docs/stages/round-N-ssot.md` with Forbidden Zones → audit shared-module coupling & branch from sealed Prod Tag (verifying Dev/Test DB & CI auto-deploy isolation!) → apply `database-design` 4-Step Live DB Change Protocol if schema moves → pass `testing-and-acceptance` 4 release gates → merge, Tag, sync permanent master SSOTs, and archive round SSOT.
- **Urgent Bugs, Regressions, Rollbacks & Slowness**: Route directly to `git-workflow` (mid-feature hotfix / 4-gate rollback vs. fix-forward) and `debugging-and-evolution` (3-strike bug death-loop breaker, regression 4-step fix, safe prod incident/performance diagnosis, dependency upgrades).

## 4. Full-Stack Legacy Triage Order (三端全乱老项目急救顺序)

When an existing project's frontend, backend, and database are **all** messy, **changing DB columns or rewriting UI pages first breaks everything at once**. Enforce this strict stabilization order:

1. **Step T1 — Backup, Freeze Scope & Wire OSS Guardrails**: Back up the live database first. Capture actual v1 business truth in `docs/project-charter.md` + `docs/vision.md`, install lean root `AGENTS.md` (banning `migrate reset` and ad-hoc edits), and mount staged-only `lefthook.yml` + `pre_commit_gate.py`.
2. **Step T2 — Stabilize Backend Shell First (`backend-skeleton` Retrofit B1)**: Fix runtime commands, add `/health`, `request_id` logging, and global error boundary **without changing existing external API JSON shapes yet** → `git commit`.
3. **Step T3 — Expand-and-Contract Database (`database-design` Retrofit)**: Snapshot baseline DDL, add indexes and clean columns/tables additively, and backfill data safely without dropping active columns → `git commit`.
4. **Step T4 — Parallel Frontend Skeleton & Module-by-Module Live Cutover (`frontend-skeleton` Retrofit)**: Add `tokens.css`, `AppShell`, and `services/` DTO adapters **wired to ≥1 pilot page immediately** (never 0-reference placeholder shells), then migrate **one business domain end-to-end (DB switch + Backend service + Frontend page, compiling green per domain) per Git commit**.
