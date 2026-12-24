---
name: fullstack-workflow
description: Orchestrates end-to-end Vibe Coding full-stack delivery under First-Principles v2.0 governance—immutable Control-Plane OSS guardrails (`run_guardrails.py` + read-only `configs/*`), sub-second Live Canary toolchain self-verification (`scan_repo_context.py --verify-ready`), compiler-semantic 3-Tier Topology DAG (`Core -> Peers -> Shell`), dual-mode human delegation (Interactive vs. Locked-SSOT Takeover with strict `<=20` single-domain atomic batches), Tier 0–2 independent `Model: "pro"` grading, bidirectional SSOT backflow, and two-layer memory (`vision.md` + Rule-of-2 `AGENTS.md`). Use when building or auditing a full-stack product, wiring non-bypassable code guardrails, rescuing legacy repos, or retiring `engineering-workflow`.
---

# Full-Stack Vibe Coding Orchestrator (`v2.0` 控制面隔离—活体探针—三层拓扑总控流水线)

Do **not** cram product design, frontend pages, database tables, backend endpoints, testing, and deployment into one sprint, and **never let the athlete hold the referee's ruler**. This orchestrator routes each phase across all 9 specialist skills (`project-kickoff`, `frontend-skeleton`, `database-design`, `backend-skeleton`, `testing-and-acceptance`, `security-audit`, `deployment-and-ops`, `git-workflow`, `debugging-and-evolution`) under an **immutable Control-Plane OSS engine** ([scripts/run_guardrails.py](scripts/run_guardrails.py)).

## 1. First-Principles Step-0 Pre-Flight & Three Architectural Pillars

1. **Pillar 1 — Immutable Control-Plane Separation (`run_guardrails.py` + `configs/*`)**:
   - Generic complexity, nesting, barrel-file, clone, doc-link, and 3-tier DAG rules live **immutably inside this skill's `configs/`** (`biome.json`, `oxlint.json`, `ruff.toml`, `clippy.toml`, `depcruise.cjs`, `jscpd.json`, `lychee.toml`)—AI **never** weakens or scopes out directories via in-repo `per-file-ignores` or narrowed globs.
   - Target repos declare **only** project topology (`.ls-lint.yml` `regex:^...$` folder whitelists, `sgconfig.yml` + `rules/ast-grep/`, `knip.json`, optional `guardrails.topology.json` / `tach.toml`) and a minimal `lefthook.yml` delegating straight to `run_guardrails.py` ([references/oss-guardrail-configs.md](references/oss-guardrail-configs.md)).
2. **Pillar 2 — Live Canary Toolchain Self-Verification (`--verify-ready` MUST exit `0`)**:
   - Entering or auditing any repo: run `python ~/.agents/skills/fullstack-workflow/scripts/scan_repo_context.py --root . --verify-ready`, then read `docs/vision.md`, root + nested `**/AGENTS.md`, and `docs/progress.md` (brake immediately on `.git/index.lock`, `<10m` concurrent dirty files, or `MM`/`RM` drift).
   - `--verify-ready` executes **live poison canary probes** (proving `depcruise` under active TS/SWC catches cycles, `ruff --ignore-noqa` catches 5-level `tests/` nesting, and `biome`/`oxlint` catch barrels & deep nesting). Auto-install missing CLIs and wire topology files until `--verify-ready` exits `0` **before editing business code**.
3. **Pillar 3 — Compiler-Semantic 3-Tier Topology DAG (`Core -> Peers -> Shell`) & Dual-Mode Delegation**:
   - **3-Tier Topology**: `Core` (`db`, `crypto`, `ports`, `error`, `http`, `infra`, `shared`, `services`) never imports `Peers` or `Shell`; `Peers` (`modules/*`, `repos/*`, `features/*`, domain peers) form a **strict compiler-level DAG across sibling domains** (piercing `lib.rs` `pub use` re-exports while allowing cohesive intra-domain files); `Shell` (`app`, `hub`, `main`) wires everything one-way and is never imported upward.
   - **Dual-Mode Delegation**: *Interactive Mode* stops after each sub-stage for user review; *Delegated Takeover Mode* (when user approves a locked Stage SSOT and says *"接手/执行"*) auto-commits **strictly single-domain atomic batches (`<=20` substantive logic files hard-blocked, pure renames & multi-line imports auto-exempted)** and **hard-stops** on Spec conflicts, any exemption request, or before `git push` / `main` merge.

## 2. Risk-Tiered Execution, Calibrated Budgets & Truth Backflow

- **Tier 0 (`<=3` files, low risk)**: Edit, pass `run_guardrails.py --staged`, report. **Tier 1**: Track in one `docs/stages/stage-N-ssot.md`.
- **Tier 2 (money/billing, auth/RBAC, live migrations, large refactors, prod release)**: Spawn an **Independent Grader Subagent** (`invoke_subagent` with **`Model: "pro"`**), feeding *only* Spec + `docs/vision.md` + `git diff` + touched files, requiring `exit 0` from `scan_repo_context.py --verify-ready` and `run_guardrails.py --diff-range <base>..HEAD` on the **final locked `HEAD` SHA** (any post-audit commit requires re-running `run_guardrails.py`).
- **Calibrated Hygiene**: Production files `<=800L` free (`>1200L` hard cap; test suites `>1500L` hard cap); control-flow nesting `<=4` (`clippy = 6`); cognitive complexity `<=20` (`.tsx` JSX & Rust `<=30`), enforced across **both production and test scripts**; zero `#[allow]`/`#[expect]`/`@ts-ignore`/`biome-ignore`/`# noqa` suppressions and zero forwarding shells.
- **Bidirectional Truth Backflow & Two-Layer Memory**: Sync Stage SSOT changes upward to master SSOTs (`Correction Log` at bottom, `lychee --offline` `0` broken links) *after* verification passes; keep `docs/vision.md` `<=40L` and prune `AGENTS.md` via **Rule-of-≥2** ([references/integration-and-governance.md](references/integration-and-governance.md)).

## 3. Greenfield 5-Phase Pipeline & Legacy Triage Order

- **Greenfield**: **Phase 0 (`project-kickoff`)** Charter + `vision.md` → **Phase 1 (`frontend-skeleton`)** Tokens, `AppShell`, `services/`, typed mock flows → **Phase 2 (`database-design`)** 3NF + snapshots, 2× clean migration/seed → **Phase 3 (`backend-skeleton`)** 4 foundation lines + 7-Step Acceptance → `backend-ssot.md` + `--verify-ready` (`0`) → **Phase 4–5** Vertical-slice cutover, `testing-and-acceptance`, `security-audit`, `deployment-and-ops`, `git-workflow`, `debugging-and-evolution`.
- **Legacy Rescue**: **T1** Backup DB + `vision.md` + wire Control-Plane `lefthook.yml` until `--verify-ready` exits `0` (Mode A/B for `engineering-manifest.json`) → **T2** Stabilize backend `/health` + `request_id` + error boundary → **T3** Expand-and-Contract DB → **T4** Frontend tokens/adapters + **1 domain per `<=20`-file commit**.
