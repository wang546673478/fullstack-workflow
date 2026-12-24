# Full-Stack Workspace Layout, Unified `AGENTS.md`, Cutover Checklist & Anti-Gaming Governance

Use these cross-layer standards whenever `fullstack-workflow` coordinates multiple layers in one repository.

---

## 1. Recommended Full-Stack Directory Layout

Keep the repository root clean, predictable, English `kebab-case`, and locked symmetrically via `.ls-lint.yml`:

```text
<project-slug>/                # e.g., task-manager, booking-hub
├── AGENTS.md                  # Slim master constitution (verified clickable Markdown links only!)
├── README.md                  # One-command local startup & architecture overview
├── .env.example               # Root / Docker infrastructure env template
├── lefthook.yml               # 1-line delegate to immutable Control-Plane `run_guardrails.py`
├── .ls-lint.yml               # Symmetric top-level directory & naming regex whitelist
├── sgconfig.yml               # Whole-repo ast-grep negative-scope AST rules (`rules/ast-grep/`)
├── docker-compose.yml         # Local PostgreSQL / MySQL (+ optional Redis only if justified)
├── docs/                      # Single-Source-of-Truth (SSOT) specifications (verified by `lychee --offline`)
│   ├── vision.md              # Immutable North Star (<=40L product & safety redlines)
│   ├── progress.md            # Cross-session tracker: current phase, live vs. mock modules, next step
│   ├── project-charter.md     # Phase 0: Product scope, v1 MVP boundaries, domain objects
│   ├── frontend-skeleton-plan.md # Phase 1: Visual style, UI lib, tokens, layout & module rules
│   ├── database-design-plan.md   # Phase 2: Entities, relations, 3NF/snapshots, schema plan
│   └── backend-ssot.md        # Phase 3: Verified backend stack, directory table, 11 JSON envelopes & runtime evidence
├── frontend/                  # (or apps/web) Managed under frontend-skeleton + biome/oxlint/knip/depcruise
└── backend/                   # (or apps/api) Managed under backend-skeleton + database-design + clippy/ruff/tach
```

---

## 2. Unified Slim Full-Stack `AGENTS.md` Master Template (`Ep03`, `Ep20`, `Ep22`, `Ep30`)

Place in the auto-read path of the active coding agent (`AGENTS.md` / `GEMINI.md` / `CLAUDE.md`) **after** tech stack & skeletons are locked. **Mandatory Link Rule**: Write every referenced repo file/directory inside `AGENTS.md` (and any nested `**/AGENTS.md`) as a standard relative Markdown link `[name](relative/path)`—**only linking SSOT files that actually exist on disk, and never using `path.rs:30` colon-line suffixes**—so `lychee --offline` catches stale paths immediately on every refactor:

```markdown
# Project Engineering Constitution (`AGENTS.md`)

## 1. Product Scope, Stage SSOT & Anti-Drift ([Vision](docs/vision.md), [Progress](docs/progress.md))
- Run `scan_repo_context.py --root . --verify-ready` (must exit `0`; auto-install any missing OSS guardrail first), then read [docs/vision.md](docs/vision.md), [docs/progress.md](docs/progress.md) (plus [docs/project-charter.md](docs/project-charter.md) when present), and the active Stage SSOT (`docs/stages/*.md`). Implement **only** the current sub-stage, stop to report 3-group evidence (`completed vs. remaining`, `exact files + omissions/extras`, `verification output + next sub-stage`), and wait for confirmation before advancing.
- Write any chat requirement adjustment back into the Stage SSOT before coding. If a change touches foundation pillars (tech stack, directory layout, core DB schema, auth, payment), **STOP** and output an Impact Assessment first.

## 2.Immutable Control-Plane Guardrails, 3-Tier Topology & Anti-Gaming
- **Immutable Control-Plane (`run_guardrails.py`)**: All complexity, nesting, dead-code, clone, link, and 3-tier DAG rules execute from the skill's read-only `configs/*` across **every** repo file (prod, scripts, and tests)—never add `per-file-ignores`, narrow globs, or downgrade `error`/`-F` to `warn`.
- **3-Tier Topology DAG (`Core -> Peers -> Shell`)**: `Core` (`db`, `ports`, `error`, `http`, `infra`, `shared`, `services`) never imports `Peers` or `Shell`; `Peers` (`modules/*`, `repos/*`, `features/*`) form a strict compiler-level DAG across sibling domains (no `lib.rs` `pub use` cycle disguises); `Shell` (`app`, `hub`, `main`) is never imported upward.
- **Zero Suppression & Zero Shells**: Never add `#[allow(...)]`, `#[expect(...)]`, `biome-ignore`, `@ts-ignore`, `oxlint-disable`, or `# noqa`. Clean every touched legacy file in the same commit.

## 3. Frontend Guardrails ([docs/frontend-skeleton-plan.md](docs/frontend-skeleton-plan.md))
- Reuse locked framework conventions, UI library, single icon set, and layout shells. Extract UI patterns repeated **>2 times** into reusable components.
- Pull all styles/z-indexes from [tokens.css](frontend/src/styles/tokens.css), obey negative token prohibitions, and enforce feature isolation + 0 runtime circular dependencies via `.dependency-cruiser.cjs`.

## 4. Database & Backend Guardrails ([docs/database-design-plan.md](docs/database-design-plan.md), [docs/backend-ssot.md](docs/backend-ssot.md))
- **Migration First & Zero Data Loss**: Update tracked migrations before any DB change. **Never** run `migrate reset`, `DROP TABLE`, or `TRUNCATE` on existing data without a verified backup and explicit user approval.
- Obey 4-layer separation, 11 JSON envelopes, redacted `request_id` operational logs, symmetric top-level folder regex whitelists (`.ls-lint.yml`), whole-repo SQL isolation (`ast-grep`), and acyclic module imports (`pre_commit_gate.py --check-rust-dag` / `tach`).

## 5. Git, Strict `<=20` Single-Domain Batches & Doc-Link Discipline
- Keep substantive logic edits strictly to **1 domain (`<=20` files hard-blocked via `--strict-batch`)** per compile-green commit (pure `git mv` renames and multi-line `import`/`use` syncs auto-exempted).
- Stage candidate files first, then pass `run_guardrails.py --staged` (and full `run_guardrails.py --root .` before closeout/push) with zero skipped/ignored tests and zero broken `lychee --offline` doc links. Update SSOT status to `Done` **only after** E2E and Tier-2 `Model: "pro"` `APPROVE` complete on the final locked SHA.
```

---

## 3. Pilot Vertical-Slice & Mock-to-Live Cutover Checklist (首次联调去 Mock 验收单)

Run these 7 checks on the **first real end-to-end slice** in Phase 4 before bulk-implementing remaining modules:

- [ ] **1. One-Command Local Boot**: Database container, backend server (`/health` = `200`), and frontend dev server start cleanly from documented `README.md` commands and `.env.example`.
- [ ] **2. CORS & Auth Credential Round-Trip**: Frontend login/session token or `HttpOnly` cookie crosses CORS cleanly; expired/invalid auth returns `401` and triggers **one** clean redirect to `/login` without toast storms.
- [ ] **3. Cross-Layer Serialization Alignment**:
  - 64-bit `BIGINT` IDs arrive in browser JSON as `string` (zero precision truncation).
  - Money fields (`*_cents` + `currency`) format accurately in frontend adapters (`1990` → `¥19.90`).
  - UTC ISO-8601 timestamps render accurately in the user's local timezone.
- [ ] **4. List vs. Empty vs. Object Envelopes**: Real backend `200` empty list (`items: [], total: 0`) renders `<EmptyState />` cleanly; paginated list renders table + total; single object detail renders without null crashes.
- [ ] **5. Error Feedback & `request_id` Traceability**: Triggering a `400`/`422` validation failure or `403` permission block shows a clean user-facing message in UI while preserving `request_id` matching the backend error log.
- [ ] **6. Clean Mock Switch-Off**: Turning off `USE_MOCK` for the migrated module leaves zero dead mock imports or hardcoded fake data inside UI components (`knip` exits `0`).
- [ ] **7. Git Checkpoint & Progress Sync**: Update `docs/progress.md`, verify `lychee --offline`, and commit the working vertical slice (`feat(<module>): complete end-to-end vertical slice`) before starting Module #2.

---

## 4. Cross-Session Progress Tracker Template (`docs/progress.md`)

Keep under 30 lines so any new AI session grasps project state in 3 seconds:

```markdown
# Project Delivery Progress

- **Current Phase**: [Phase 0 Charter / Phase 1 Frontend / Phase 2 DB / Phase 3 Backend SSOT / Phase 4 Vertical Slices]
- **Last Verified Git Checkpoint**: `[commit hash / summary]`

## v1 Module Status
| Module | Frontend Flow | DB Migration | Backend API | Live Cutover (Mock Off) |
| :--- | :--- | :--- | :--- | :--- |
| `auth` | Done | Done | Done | Verified |
| `[core-module]` | Mocked | Done | In Progress | Pending |

## Next Immediate Step
- [Exact single slice or gate to execute next]
```

---

## 5. Pre-Ship Security & Delivery Gate (v1 交付/上线前最终安全门禁)

Verify all 6 checks before pushing to a public repo or deploying v1 online:

- [ ] **1. Full-History Secret & Leak Guard**: `.gitignore` excludes `.env*` (except `.env.example`), local `.db`/`.sqlite`, uploads, keys/certs, `dev-docs/`, and IDE logs; `gitleaks detect --source . --redact` exits `0`.
- [ ] **2. Production Mode Switches**: `USE_MOCK=false`, debug stack traces disabled (`DEBUG=false` / `NODE_ENV=production`), and `CORS_ORIGINS` locked to real domains (no wildcard `*` with credentials).
- [ ] **3. Bootstrap Credential Safety**: Any default admin password, JWT secret, or webhook signing secret from dev `.env.example` has been replaced with strong unique production values.
- [ ] **4. File Upload & External Quota Bounds**: Upload size/MIME restrictions and LLM/SMS/API rate limits or user quotas are active so a single abusive client cannot exhaust wallet credits or disk space.
- [ ] **5. Database Backup & Migration Dry-Run**: Production database automated backups (or dump script) verified, and pending migrations tested cleanly without destructive resets.
- [ ] **6. Charter v1 Acceptance Sign-Off**: Every checkbox in `docs/project-charter.md` Section 8 ("第一版验收规则") has been tested end-to-end with real evidence.

---

## 6. Bidirectional Truth Backflow, `Correction Log` & `lychee` Link Integrity (`双向受控回流`)

Do **not** create twin `*-current.md` + `*-history.md` file pairs. Keep one living document per domain, explicitly tag claims when mixed (`[Verified-Code]`, `[Verified-Runtime]`, `[Mock/Stub]`, `[Known-Bug]`, `[Target-Plan]`), format every repo path reference as a relative Markdown link `[file](path)`, and enforce **both directions** of truth backflow:

1. **Runtime / Code → Doc Backflow**: Whenever code inspection or live testing disproves a baseline claim, fix the document immediately and append 1 row to its bottom `Correction Log`. (Conversely, if buggy code violates a user-confirmed Spec, fix the code—never silently weaken the Spec.)
2. **Stage SSOT → Top-Level Master Skeleton Upward Sync**: Whenever a stage execution plan (`docs/stages/stage-N-ssot.md`) adopts an option that changes table counts/names, directory paths, or API envelopes compared to top-level master SSOTs (`docs/database-design-plan.md`, `docs/backend-ssot.md`, `docs/frontend-skeleton-plan.md`), **update the top-level master SSOT, append a `Correction Log` row, and pass `lychee --offline` in the exact same stage-closing commit**.

```markdown
## Baseline Correction Log (事实纠偏与阶段上浮同步记录)
| Date / Commit | Corrected Fact | Proof (File / Command / Stage SSOT) |
| :--- | :--- | :--- |
| `2026-12-20` | `/api/v1/orders` returns `items` (not `data.list`) | [orders.ts](../backend/routes/orders.ts) |
| `2026-12-22` | Phase 4A kept 227 live physical table names (Option A) | [stage-phase4-ssot.md](stages/stage-phase4-ssot.md) |
```

---

## 7. `engineering-manifest.json` Bridge (Mode A) & Clean Decommission (Mode B)

Whenever `scan_repo_context.py` detects `engineering-manifest.json` or `<!-- engineering-workflow:start -->` in `AGENTS.md`:

### Mode A — Seamless Coexistence (7 Hard Compatibility Rules when keeping `engineering-workflow` active)
1. **Control-Plane Freeze**: Never edit `engineering-manifest.json`, `scripts/check_project.py`, or any path under `control_plane.protected_paths` unless explicitly requested.
2. **Hash-Marker Preservation**: Never edit text inside `<!-- engineering-workflow:start --> ... <!-- engineering-workflow:end -->` or `<!-- engineering-review:... -->` blocks.
3. **Co-Stage Triggered `documentation_impact` Docs + Keep Relative Links Valid**: Update and `git add` every triggered `document_ids` target in the same commit, updating moved file links inside `planning/`.
4. **Zero Unstaged Tracked Drift**: Keep the working tree completely clean of unstaged tracked edits before running `check_project.py --mode commit`.
5. **Safe Report Output Path**: Write checker reports only to `.gitignore`-excluded `work/<TASK-ID>-<mode>-current.json` inside repo root.
6. **Preserve `baseline.status` & `skill_review` Fields**: Keep existing manifest/doc metadata intact.
7. **Wire into Local Gate Runner**: Chain `python <path>/check_project.py --root . --manifest engineering-manifest.json --mode commit --task <ACTIVE-TASK-ID> --run-checks` inside the local gate script.

### Mode B — 4-Step Clean Decommission Protocol (when retiring `engineering-workflow`)
Execute all 4 surgical steps in **one dedicated, verified commit** on a clean working tree:
1. **Step D1 — Grep All Code, Scripts AND Docs & Relocate Live Assets**: Search **all** non-`planning/` code, CI, deploy scripts, test scripts, **`docs/**/*.md` indexes (e.g., `docs/README.md`)**, and **nested `**/AGENTS.md` files** for references to `engineering-manifest.json`, `check_project.py`, `planning/`, and `.planning/`. Relocate live runtime/test assets (such as migration SHA-384 `.tsv` manifests) into permanent domain folders (`docs/` or `<backend>/migrations/`) and update every reference.
2. **Step D2 — Purify Root & Nested `AGENTS.md` + Add `docs/vision.md`**: Remove `<!-- engineering-workflow:start --> ... <!-- engineering-workflow:end -->` blocks and stale flat-file path rules across root `AGENTS.md` AND every nested `**/AGENTS.md`. Create `docs/vision.md` (`≤40` lines) and `docs/project-charter.md` (if missing), using clickable relative Markdown links.
3. **Step D3 — Remove Control-Plane & Duplicate Ledgers**: Delete `engineering-manifest.json` (and tracked `scripts/check_project.py`), remove `planning/` and `.planning/` so **one** SSOT directory (`docs/`) remains.
4. **Step D4 — Verify Zero Broken Links & Zero Collateral Breakage**: Run **`lychee --offline --include-fragments AGENTS.md "**/AGENTS.md" README.md "docs/**/*.md"`** (proving zero dead links to deleted `planning/` or `engineering-manifest.json`) plus the full OSS guardrail & unit/contract test suite, then commit (`chore(workflow): decommission engineering-workflow and consolidate on fullstack-workflow SSOT`).

---

## 8. Anti-Gaming Executable Guardrails: 6 Loopholes Closed Permanently

1. **Loophole 1 — Item-Level `#[allow(dead_code)]`, `# noqa`, `biome-ignore` & Missing `gitleaks`**:
   - *Old failure*: Blocking only `#![allow(dead_code)]` let AI paste item-level `#[allow(dead_code)]` on unused struct fields/functions or drop `gitleaks` from `lefthook.yml` when uninstalled.
   - *Hard Fix*: Rust runs compiler-native **`-F dead_code -F unused_imports -F clippy::excessive_nesting -F clippy::cognitive_complexity`** (`forbid` overrides every `#[allow]` with `error[E0453]`); Python runs `ruff --ignore-noqa`; `pre_commit_gate.py` blocks newly staged inline suppressions AND blocks commits if `gitleaks`/`secretlint` is missing; `scan_repo_context.py --verify-ready` forces auto-installation before coding.
2. **Loophole 2 — 5..15-Line `pub use` / `export from` Forwarding Shells & Unsymmetrical Root Folders**:
   - *Old failure*: Line-count shell checks (`<=4` lines) were bypassed by 6–12 line multi-line `pub use` re-exports, and locking `service/src` left `storage/src` full of legacy top-level folders.
   - *Hard Fix*: Biome `"noBarrelFile": "error"` + `"noReExportAll": "error"` (TS/JS) and `pre_commit_gate.py` semantic zero-definition shell detection (Rust/Python) reject pure re-export files **regardless of line count**; `.ls-lint.yml` locks **every** production source root symmetrically.
3. **Loophole 3 — Arbitrary 500L File / 150L Function Caps vs. Unchecked Deep Nesting**:
   - *Old failure*: Hard 500L file / 150L function caps forced AI to slice cohesive single-page forms and flat SQL transactions into scattered fragments, while 6-level nested monster functions survived inside 250-line files because complexity rules were downgraded to `warn` / `-W`.
   - *Hard Fix*: Drop function line caps and 500L file caps (`<=800L` free, `>1200L` hard cap). Enforce **Control-Flow Nesting Depth `<= 4`** (`clippy.toml` `excessive-nesting-threshold = 6`, `Oxlint max-depth: 4`, `Ruff PLR1702` with `preview = true`) and **Cognitive Complexity `<= 20`** (`.tsx` JSX views & Rust `.await?` serial transactions `<= 30`) at **`ERROR` / `-F` level** on every touched file (**4-Step Flattening Playbook**: Guard clauses/early `?` return → Extract cohesive inner loop/match body → Strategy/lookup table → Reuse shared helpers checked via whole-repo `jscpd`).
4. **Loophole 4 — Secondary-Language, Script, Hollow-Config & Orphan-Snapshot Scope Holes**:
   - *Old failure*: `deploy/*.py`, `scripts/*.py`, secondary packages, 0-byte empty `{}` linter configs, and backup snapshot files (`*.before-*.tsx`) bypassed narrow `frontend/src` or `backend/` checks.
   - *Hard Fix*: `scan_repo_context.py --verify-ready` detects **every** language extension in the repo (prioritizing manifests/code ahead of static asset folders) and validates **config content fingerprints** (blocking empty files, `warn`/`off` downgrades, and fake `exit 0` Git hooks); `pre_commit_gate.py` blocks `*.before-*` / `.bak` snapshots, `*[-_]part1`/`*[-_]remaining`/`*[-_]supplement` splits, and `staged=0` empty runs.
5. **Loophole 5 — Mechanical Import-Sync Starving Always-Green Refactors**:
   - *Old failure*: Counting raw staged file count (`<=20`) or single-line diff regexes miscounted Prettier/Rustfmt multi-line `import { ... }` / `use { ... }` caller updates during module moves.
   - *Hard Fix*: `pre_commit_gate.py` compares import-stripped before/after file blobs (`git diff -M85%`) to 100% auto-exempt pure renames and multi-line import syncs while warning at **`21–30`** and hard-blocking at **`> 30` substantive logic-modified files** per compile-green commit.
6. **Loophole 6 — Fast-Model Self-Grading & Stale `AGENTS.md` / Doc Links**:
   - *Hard Fix*: Pin Tier 2 Graders explicitly to **`Model: "pro"`** with live `pre_commit_gate.py --diff-range` execution, require clickable Markdown links (zero `:line` suffixes) for all existing repo paths in `**/AGENTS.md` and active SSOTs, and enforce `lychee --offline` (`lychee.toml`) on every doc/move commit.
