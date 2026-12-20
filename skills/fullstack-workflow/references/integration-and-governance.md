# Full-Stack Workspace Layout, Unified `AGENTS.md` & Cutover Checklist

Use these cross-layer standards whenever `fullstack-workflow` coordinates multiple layers in one repository.

---

## 1. Recommended Full-Stack Directory Layout

Keep the repository root clean, predictable, and English `kebab-case`:

```text
<project-slug>/                # e.g., task-manager, booking-hub
├── AGENTS.md                  # Slim master constitution (pointers only, never bloated!)
├── README.md                  # One-command local startup & architecture overview
├── .env.example               # Root / Docker infrastructure env template
├── docker-compose.yml         # Local PostgreSQL / MySQL (+ optional Redis only if justified)
├── docs/                      # Single-Source-of-Truth (SSOT) specifications
│   ├── progress.md            # Cross-session tracker: current phase, live vs. mock modules, next step
│   ├── project-charter.md     # Phase 0: Product scope, v1 MVP boundaries, domain objects
│   ├── frontend-skeleton-plan.md # Phase 1: Visual style, UI lib, tokens, layout & module rules
│   ├── database-design-plan.md   # Phase 2: Entities, relations, 3NF/snapshots, schema plan
│   └── backend-ssot.md        # Phase 3: Verified backend stack, directory table, 11 JSON envelopes & runtime evidence
├── frontend/                  # (or apps/web) Managed under frontend-skeleton rules
└── backend/                   # (or apps/api) Managed under backend-skeleton & database-design rules
```

*(Note: For full-stack frameworks like Next.js / Nuxt where frontend and API routes live in one app directory, still keep `docs/` identical and enforce strict folder separation between UI components/features, server services, and DB schema/migrations.)*

---

## 2. Unified Slim Full-Stack `AGENTS.md` Master Template (`Ep03`, `Ep20`, `Ep22`, `Ep30`)

Place in the exact auto-read path of the active coding agent (`AGENTS.md` / `GEMINI.md` / `CLAUDE.md` / `.cursor/rules`) **after** tech stack & skeletons are locked—always bind placeholders to real project paths (never raw-paste generic boilerplate). Keep it **short, hard, and executable** around the 5 Core Precepts (*Design first; Never break boundaries for one feature; Never mask root causes with surface hacks; Never edit without evidence; Never claim done without verification*):

```markdown
# Project Engineering Constitution (`AGENTS.md`)

## 1. Product Scope, Stage SSOT & Anti-Drift (`docs/project-charter.md`, `docs/progress.md`)
- Read `docs/progress.md` and the active Stage Implementation SSOT (`docs/stages/*.md`) at session start. Implement **only** the current sub-stage, stop to report 3-group evidence (`completed vs. remaining`, `exact files + omissions/extras`, `verification output + next sub-stage`), and wait for confirmation before advancing or committing.
- Write any chat requirement adjustment back into the Stage SSOT before coding. If a change touches foundation pillars (tech stack, directory layout, core DB schema, auth, payment), **STOP** and output an Impact Assessment first. Never slip in v2 Deferred / Non-Goal features.

## 2. Frontend Guardrails (`docs/frontend-skeleton-plan.md`)
- Reuse locked framework conventions, UI library, single icon set, and `src/layouts/` shells. Extract any similar UI appearing **>2 times** into a reusable component.
- Pull all styles/z-indexes from `src/styles/tokens.css` AND obey negative token prohibitions (max 1 solid primary CTA per focus area, no purple-blue glow slop, no nested card-in-card clutter, human error copy). Handle `Loading`/`Empty`/`Error`, double-submit locks, and DTO normalization in `src/services/`.

## 3. Database Guardrails (`docs/database-design-plan.md`)
- **Migration First & Zero Data Loss**: Update tracked schema/migrations before any DB change. **Never** run `migrate reset`, `DROP TABLE`, `TRUNCATE`, or destructive drops on existing data without a verified backup and explicit user approval.
- Enforce English `snake_case`, 3NF (+ documented snapshots), UTC timestamps, `password_hash`, integer `*_cents` or `NUMERIC` money (never `FLOAT`), explicit status enums, `ON DELETE RESTRICT` + default `deleted_at IS NULL` scoping, FK/pagination indexes, `BIGINT`→`string` JSON serialization, and no base64/JSON-file-as-DB anti-patterns.

## 4. Backend Guardrails (`docs/backend-ssot.md`)
- Read `docs/backend-ssot.md` before backend edits. Obey its directory responsibility table, 4-layer separation, 11 JSON envelopes, redacted `request_id` operational logs, and fixed runtime commands. Maximize native framework reuse; enforce all business rules and object ownership (`user_id`/`workspace_id`) server-side.

## 5. Git & Tombstone Cleanup Discipline
- Never commit unverified edits or unrelated files; never push to remote (check private/public & exclude `dev-docs/` + secrets) or run destructive Git resets without pre-audit and explicit confirmation.
- After each feature passes testing, list and clean temporary debug prints, one-off scripts, hardcoded fake data, and unauthenticated test endpoints—while **strictly preserving** formal regression tests and critical operational audit logs.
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
- [ ] **6. Clean Mock Switch-Off**: Turning off `USE_MOCK` for the migrated module leaves zero dead mock imports or hardcoded fake data inside UI components.
- [ ] **7. Git Checkpoint & Progress Sync**: Update `docs/progress.md` and commit the working vertical slice (`feat(<module>): complete end-to-end vertical slice`) before starting Module #2.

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

- [ ] **1. Secret & Local Data Leak Guard**: `.gitignore` excludes `.env*` (except `.env.example`), local `.db`/`.sqlite` files, upload directories, keys/certs, and IDE logs; `git status` / `git diff` confirms zero real API keys or passwords committed.
- [ ] **2. Production Mode Switches**: `USE_MOCK=false`, debug stack traces disabled (`DEBUG=false` / `NODE_ENV=production`), and `CORS_ORIGINS` locked to real domains (no wildcard `*` with credentials).
- [ ] **3. Bootstrap Credential Safety**: Any default admin password, JWT secret, or webhook signing secret from dev `.env.example` has been replaced with strong unique production values.
- [ ] **4. File Upload & External Quota Bounds**: Upload size/MIME restrictions and LLM/SMS/API rate limits or user quotas are active so a single abusive client cannot exhaust wallet credits or disk space.
- [ ] **5. Database Backup & Migration Dry-Run**: Production database automated backups (or dump script) verified, and pending migrations tested cleanly without destructive resets.
- [ ] **6. Charter v1 Acceptance Sign-Off**: Every checkbox in `docs/project-charter.md` Section 8 ("第一版验收规则") has been tested end-to-end with real evidence.

---

## 6. Stage Implementation SSOT & Anti-Drift Execution Prompts (`Ep21`, `Ep44`)

- **拆分当前大阶段实施真源文档 (`docs/stages/stage-N-ssot.md`)**:
  > “请根据功能清单和阶段计划，只把当前这个大阶段细化成一份实施真源文档（`docs/stages/stage-1-ssot.md`）。拆成几个子阶段和具体步骤，逐条写明：做什么、完成标准、涉及哪些功能、哪些老模块是禁区不许碰、怎么验证、暂时不做什么。先不要写代码。”
- **子阶段防漂移单步执行**:
  > “严格遵守 Agent 宪法和当前实施真源文档，只实施当前这一个子阶段，严禁越界。做完立刻停下汇报（完成了什么、改了哪些文件、有无漏做或多做、实测证据、下一子阶段是什么），不要自动进入下一子阶段，也先不要提交 Git。”
- **非技术用户通用三问验收法**:
  > “这一块我要验收，请用大白话告诉我三件事：1. 核心流程是哪几步，我从哪里开始能亲手走一遍？2. 你跑了哪些测试，分别是通过还是失败（贴真实输出）？3. 还有哪些情况你只用了假替身（Mock）或根本没有验证过？不要只回复‘已完成’。”

---

## 7. Lightweight Baseline vs. Spec Separation & Bottom `Correction Log`

Do **not** create twin `*-current.md` + `*-history.md` file pairs. Keep one living document per domain, explicitly tag claims when mixed (`[Verified-Code]`, `[Verified-Runtime]`, `[Mock/Stub]`, `[Known-Bug]`, `[Target-Plan]`), and record factual baseline corrections in a 3-line bottom table:

```markdown
## Baseline Correction Log (事实纠偏记录 — 仅在代码/实测证伪原文档描述时追加)
| Date / Commit | Corrected Fact | Proof (File / Command) |
| :--- | :--- | :--- |
| `2026-12-20` | `/api/v1/orders` returns `items` (not `data.list`) | `backend/routes/orders.ts:42` |
```

---

## 8. `engineering-manifest.json` Seamless Compatibility Bridge (双工作流无损兼容桥)

Whenever `scan_repo_context.py` or root inspection detects `engineering-manifest.json` or `<!-- engineering-workflow:start -->` in `AGENTS.md` (e.g., repos governed by `engineering-workflow` in Codex/GPT), obey these **7 Hard Compatibility Rules** so switching between Antigravity and Codex never trips `check_project.py` blockers:

1. **Control-Plane Freeze**: Never edit `engineering-manifest.json`, `scripts/check_project.py`, or any path under `control_plane.protected_paths` (and never set `ENGINEERING_CONTROL_PLANE_APPROVED=1`) unless the user explicitly asks to modify the control plane.
2. **Hash-Marker Preservation**: Never edit or reformat text inside `<!-- engineering-workflow:start --> ... <!-- engineering-workflow:end -->` or `<!-- engineering-review:... -->` blocks; place new notes outside hash-bound markers.
3. **Co-Stage Triggered `documentation_impact` Docs**: Before committing, match touched source paths against the active task's `documentation_impact[].when_paths` in `engineering-manifest.json` and update + `git add` **every** triggered `document_ids` target in the same commit (update the `IMPACT` doc even for pure internal refactors).
4. **Zero Unstaged Tracked Drift**: `check_project.py --mode commit` rejects unstaged tracked edits or partially staged files—keep the working tree clean before running commit checks.
5. **Safe Report Output Path**: Write checker reports only to `work/<TASK-ID>-<mode>-current.json` or `.gitignore`-excluded scratch paths so receipt generation never dirties tracked files.
6. **Preserve `baseline.status` & `skill_review` Fields**: When closing or updating a bound task, keep existing required manifest/doc metadata valid rather than stripping unfamiliar fields.
7. **Pre-Handoff Gate Command**: Before handing a bound repo back to Codex/GPT, run:
   `python scripts/check_project.py --root . --manifest engineering-manifest.json --mode commit --task <ACTIVE-TASK-ID> --run-checks`
