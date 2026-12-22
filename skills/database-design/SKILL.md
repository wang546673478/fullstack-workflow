---
name: database-design
description: Designs clean, maintainable database schemas and migration foundations from business flows before creating tables—covering domain entity extraction, relationship modeling, DB/Redis selection, 3NF & snapshot verification, column/index/money/status standards, schema-first Git governance, and messy-DB retrofitting. Use when designing a database, creating or modifying tables/ORM models/migrations, choosing PostgreSQL/MySQL/SQLite/Redis, or when the user mentions "数据库设计", "建表", "数据库对象", or "数据库乱/表关系对不上".
---

# Database Design (数据库设计先行法)

Never jump straight from a vague prompt into `CREATE TABLE`. Poor schema design drags frontend, APIs, permissions, payments, analytics, and query performance into costly rewrites.

*Full-Stack Pipeline (`fullstack-workflow`)*: Derive entities from `docs/project-charter.md` (`project-kickoff`) and shaped UI screens (`frontend-skeleton`) so tables are never guessed out of thin air; once DB migrations and seeds pass, hand off to `backend-skeleton`.

## Workflow

### Step 0: Check Readiness (Frontend Flows vs. Spec)
- **If frontend flows/pages exist**: Reverse-engineer required entities, states, and actions directly from every screen and user journey.
- **If backend-first or spec-only**: Interview the user around missing workflow steps before modeling so hidden business objects (audit logs, refunds, time slots, join tables) are not skipped.

### Step 1: Extract Business Objects First (No Tables Yet)
- List all core domain objects and state what business scenario each object serves (e.g., E-commerce: `user`, `product`, `order`, `payment`, `address`; Admin: `user`, `role`, `permission`, `operation_log`).
- Confirm completeness—including SaaS workspace/tenant isolation (`org_id`/`workspace_id`) if multi-user teams may exist—before discussing columns.

### Step 2: Confirm Entity Relationships & Explain Why
- Map **1:1**, **1:N**, and **M:N** (explicit junction tables like `user_roles`) across all objects.
- State clearly **which table holds which foreign key** (e.g., `orders.user_id`, `comments.article_id`) and **why**, plus safe deletion rules (`RESTRICT` vs. cascade), so the user can verify business truth.

### Step 3: Choose Database Engine, Redis Boundary & Deployment Topology
Select mature, well-documented defaults (details in [references/engine-and-field-standards.md](references/engine-and-field-standards.md)):
- **PostgreSQL / MySQL**: Default for online multi-user apps (SaaS, admin panels, e-commerce, content platforms, booking/order systems).
- **SQLite**: Local desktop tools, CLI apps, or single-node lightweight utilities.
- **Redis Restraint**: Redis is an auxiliary layer (cache, sessions/OTP, rate limits, queues), **never** the primary database. Do **not** introduce Redis unless cache, queue, or high-concurrency needs are explicit.
- **Pre-Launch Topology Gate (`Ep32`)**: Explicitly decide **Co-located Single Server** vs. **Managed Cloud DB** across 4 questions (*data monetary value, acceptable data-loss window RPO, acceptable downtime RTO, ops budget*). Prefer Managed Cloud DB once real users/payments exist; if co-located on one server, **automated off-server backups + at least one real restore drill** are mandatory (same-disk backups die with the VM!).

### Step 4: Validate Tables with 3NF + Justified Snapshots
Check every table against the First Three Normal Forms:
1. **1NF (Atomic Columns)**: One clear value per column—never pack phone + address + notes into one string.
2. **2NF (Single-Object Focus & Historical Snapshots)**: Keep mutable foreign attributes out of unrelated tables (do not copy `user_avatar` into `orders`). **Exception**: Point-in-time historical snapshots (`recipient_name`, `shipping_address`, `unit_price_cents` on an order) *must* be stored and explicitly justified so later profile edits never corrupt past records.
3. **3NF (No Transitive Duplication)**: Do not store `city_name` beside `city_id`. Any denormalization for read performance must state its reason upfront.

### Step 5: Enforce Column, Type, Index & API Serialization Guardrails
Apply strict column conventions from [references/engine-and-field-standards.md](references/engine-and-field-standards.md):
- **Naming & Audit**: English `snake_case`; standard `id`, UTC `created_at`, `updated_at`, and `deleted_at` soft-delete for financial/audit-sensitive records (with partial unique indexes AND default `WHERE deleted_at IS NULL` query scoping so deleted rows never leak into lists/counts).
- **Hard Pitfalls**: `password_hash` only (never plaintext); integer minor units (`amount_cents`) or `NUMERIC(p,s)` for money (never `FLOAT`, confirm currency/decimals); explicit state enums + transitions; idempotency keys on payments/orders; object-storage keys/URLs for files (never base64 blobs in DB); baseline indexes on foreign keys and deterministic sort keys `(created_at DESC, id DESC)`.
- **DB → Frontend JSON Contract**: Serialize 64-bit `BIGINT` IDs as strings (preventing JS `Number` precision loss), timestamps as ISO-8601 UTC, and money with explicit unit semantics so `frontend-skeleton` adapters align cleanly.
- **Confirm Key Business Assumptions**: Ask about international phones, multi-currency, and future status extensions before locking column types.

### Step 6: Commit Schema/Migration Files First & Write `AGENTS.md`
- Generate `schema.sql`, ORM schema (`schema.prisma`, Drizzle, SQLAlchemy, etc.), or SQL migrations **first** as the Git-tracked Single Source of Truth—never mutate a live DB directly without a schema/migration file.
- **Zero-Data-Loss Rule**: Never run destructive reset commands (`migrate reset`, `DROP DATABASE/TABLE`, `TRUNCATE`, or force-push drops) on any database holding real user/dev data without a verified backup file and explicit user approval.
- Add the Database Guardrails from [references/templates.md](references/templates.md) to the repo's `AGENTS.md` / `GEMINI.md`.

### Step 7: Write Implementation Plan → Bootstrap DB Skeleton Only → Git Commit
1. Document the complete **Database Implementation Plan** using [references/templates.md](references/templates.md) and confirm with the user.
2. **Phase 1 Scope (DB Skeleton Only)**: Verify DB connection, run migrations to create core tables/indexes, provide an **idempotent seed script** (`UPSERT` separating required system bootstrap data like roles/permissions from dev-only sample rows), pass a read/write smoke test, and **commit to Git** (`chore: bootstrap database schema and migrations`) before writing business APIs.

## Live Production Database Changes (已上线项目数据库变更四步法 — `Ep58`)

When modifying tables/columns on a **live database with real user data**, enforce these 4 steps (templates & verbatim prompts in [references/templates.md](references/templates.md)):
1. **Audit & Split Two Bills (只读核对拆两笔账)**: Never assume local schema = prod schema; run PII-desensitized read-only prod count queries first. Split into **Bill 1: Schema DDL** (check legacy nulls/duplicates & peak table locks) and **Bill 2: Legacy Data Backfill** (verify batch updates won't accidentally trigger background crons, SMS, coupons, or deductions!).
2. **Lock Code-vs-DB Order**: Additive compatible changes = `DB first → New code second`. Destructive changes (drop/rename/unit change) = **Expand-and-Contract (`先加后删`, dual-compatible transition)**, OR a low-traffic 6-step maintenance window (`Pause ALL write sources incl. crons/queues/webhooks → Drain in-flight → Backup → Migrate → Deploy → Verify & Resume`).
3. **Safe Backfill Scripts & Isolated Rehearsal**: Backfill scripts must **(a) preview affected row count read-only first**, **(b) verify original values on write so fresh user edits are skipped & logged rather than overwritten**, and **(c) run in idempotent batches**. Never rely on *"auto transaction rollback"* for MySQL DDL (`ALTER TABLE` implicitly commits!). Rehearse on an isolated staging DB restored from prod backup with real payment/SMS severed.
4. **Single Entrypoint & Full Business Ledger Reconciliation**: Take a fresh pre-release backup, execute via **one** migration runner (no multi-replica boot race, zero dev reset/seed commands, explicit abort thresholds), reconcile **100% total sums/counts** on money/stock/permissions, flush Redis/caches, and write changes back to SSOT docs.

## Retrofitting an Existing Messy Database (存量“数据库乱/接口对不上”治理)

When tables already exist in production/dev and relations, columns, or API payloads are chaotic, **take a backup first and never drop/rename live columns or run `migrate reset` in one destructive step**:
1. **Introspect & Audit (Read-Only, Zero Row Reads)**: Export full live DDL (tables, FKs, partial/composite indexes, enums, constraints) with zero business-row reads using native/OSS tools—`pg_dump --schema-only`, `mysqldump --no-data`, `sqlite3 "file:<db>?mode=ro" ".schema"`, or cross-DB **`tbls`** / **`atlas schema inspect`** (never hand-write fragile `information_schema` scripts). Compare against ORM/migration files and map physical FKs, **code-only logical relations**, **writers vs. readers**, **JSON column shapes/consumers**, 3NF violations, float money, vague status strings, missing FK indexes, leaked soft-deleted rows, and DB-vs-API mismatches ([references/templates.md](references/templates.md)).
2. **Backup, Freeze via Baseline & `AGENTS.md`**: Back up existing data, snapshot current DB into a baseline migration, and commit `AGENTS.md` migration-first + no-reset rules immediately so ad-hoc table edits stop.
3. **Expand → Backfill → Switch → Contract**: Add clean columns/tables alongside old ones first, backfill data idempotently, switch API serializers/adapters one module per commit, and drop deprecated columns only in a final verified migration.
