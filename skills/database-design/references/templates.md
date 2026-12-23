# Database Design Templates

Use these templates during **Steps 6–7** (or when retrofitting a chaotic existing database) before executing table changes.

---

## 1. Database Implementation Plan (`docs/database-design-plan.md`)

```markdown
# Database Implementation Plan

## 1. Business Objects & Scenarios
| Object | Business Scenario / Source UI Flow | Multi-Tenant Scope |
| :--- | :--- | :--- |
| `user` | Registration, login, profile, role ownership | Global / Workspace |
| `order` | Checkout, order list, fulfillment, refund | Scoped to `user_id` |

## 2. Entity Relationships
- `users` 1 ── N `orders` (`orders.user_id` → `users.id`, `ON DELETE RESTRICT`): One user places many orders; order history must survive user deactivation.
- `users` M ── N `roles` via `user_roles` (`user_id`, `role_id` composite unique): Supports multi-role assignment per user.

## 3. Database Engine & Infrastructure
- **Primary Database**: [PostgreSQL 16 / MySQL 8 / SQLite] — *Reason*: [...]
- **Redis Needed?**: [No (YNI) / Yes — strictly for: session TTL, rate limit, queue]
- **Schema & Migration Tool**: [e.g., Prisma Migrate / Drizzle Kit / Alembic / golang-migrate / numbered SQL]
- **Local vs. Prod Setup**: [Local Docker / SQLite file; Prod managed DB + backup strategy]

## 4. Core Table Specifications
### Table: `orders` (Handles order lifecycle & checkout snapshot)
| Column | Type | Nullable | Unique / Default | Description & Constraints |
| :--- | :--- | :--- | :--- | :--- |
| `id` | `BIGSERIAL` | No | PK | Internal primary key |
| `order_no` | `VARCHAR(32)` | No | `UNIQUE` | Public order number |
| `user_id` | `BIGINT` | No | FK → `users.id` | `ON DELETE RESTRICT` |
| `total_amount_cents` | `BIGINT` | No | — | Minor currency unit (分/cents), `>= 0` |
| `currency` | `CHAR(3)` | No | `'CNY'` | ISO-4217 currency code |
| `status` | `VARCHAR(24)` | No | `'pending_payment'` | Allowed: `pending_payment`, `paid`, `cancelled`, `refunded` |
| `shipping_snapshot` | `JSONB` / cols | No | — | **Intentional 2NF Snapshot**: freezes recipient/address at purchase time |
| `created_at` | `TIMESTAMPTZ` | No | `NOW()` | UTC creation time |
| `updated_at` | `TIMESTAMPTZ` | No | `NOW()` | UTC last update time |
| `deleted_at` | `TIMESTAMPTZ` | Yes | `NULL` | Soft delete; never physically delete orders |

- **Indexes**: `idx_orders_user_created (user_id, created_at DESC)`, `idx_orders_status (status)`
- **Code-Only Logical Relations & Access Map**: *Writers*: `OrderService.create/pay/cancel`; *Readers*: `OrderQuery`, `ReconcileCron`; *JSON `shipping_snapshot` shape*: `{recipient, phone, full_address}` (immutable after `paid`).

## 5. Soft-Delete & Data Retention Policy
- **Soft-Delete Only (`deleted_at`)**: [e.g., `users`, `orders`, `payments`]
- **Physical Delete Allowed**: [e.g., `verification_codes`, `user_sessions`]

## 6. 3NF Verification & Denormalization Notes
- **1NF/2NF/3NF Check**: Passed. All columns atomic; no transitive display names duplicated.
- **Approved Snapshots / Denormalizations**:
  1. `orders.shipping_*` / `order_items.unit_price_cents`: Historical snapshot required so later address/price edits do not alter past orders.

## 7. Seed & Frontend Serialization Contract
- **Bootstrap Seeds (Prod-Safe, Idempotent `UPSERT`)**: [e.g., default roles, permissions, system settings]
- **Dev Fixtures (Dev-Only)**: [e.g., demo accounts and sample orders for smoke testing]
- **API Serialization Contract**: `BIGINT` IDs serialized as `string`; money transmitted as integer `*_cents` + `currency`; timestamps in ISO-8601 UTC; `deleted_at IS NULL` enforced by default query helpers.

## 8. Phase 1 Scope (Runnable DB Skeleton ONLY)
- Generate committed schema + initial migration files, configure DB connection, apply migrations, create indexes, and run idempotent bootstrap/dev seed + query smoke script.
- **Out of Scope for Phase 1**: Business REST/GraphQL endpoints and full service logic.

## 9. Acceptance Criteria
- [ ] Schema and initial migration files committed to Git.
- [ ] Migration applies cleanly on a fresh database (`up`) and passes connection check.
- [ ] Idempotent seed script runs twice consecutively without duplicate-key errors and queries relations back accurately.
- [ ] Foreign key constraints (`RESTRICT`), partial unique constraints, money precision, and UTC timestamps verified.
- [ ] Git checkpoint (`chore: bootstrap database schema and migrations`) created before API work.
```

---

## 2. Project Agent Constitution Snippet (`AGENTS.md` / `GEMINI.md`)

Merge these rules into the repository root `AGENTS.md` (or `GEMINI.md`) so future AI turns never corrupt the database structure:

```markdown
## Database Schema & Migration Guardrails ([docs/database-design-plan.md](docs/database-design-plan.md))

1. **Schema/Migration First (Single Source of Truth)**: Never execute ad-hoc `CREATE TABLE` or `ALTER TABLE` directly against a database without first updating the tracked schema/migration files ([migrations/](backend/migrations/) — link the exact tracked path in your repo) and stating the business reason for the change.
2. **3NF by Default, Justify Any Duplication**: Keep columns atomic (1NF), scoped to the table's primary entity (2NF), and free of transitive duplicates (3NF). Historical snapshots (e.g., order price/address at purchase) or performance denormalizations must be explicitly documented in schema comments.
3. **Field & Type Discipline**:
   - Use English `snake_case` for all tables and columns, plus UTC `created_at` and `updated_at`.
   - Never store plaintext passwords (`password_hash` only).
   - Never use `FLOAT`/`DOUBLE` for money (use integer minor units `*_cents` or exact `NUMERIC`/`DECIMAL` with explicit currency).
   - Enumerate all `status`/`type` values explicitly; never invent undocumented status strings in business code.
4. **Safe Deletions, Uniqueness & Indexes**:
   - Use `deleted_at` soft-delete (filtered out by default in read queries) and `ON DELETE RESTRICT` on financial, order, user, and audit tables; never attach `ON DELETE CASCADE` to core business history.
   - Pair soft-delete unique columns with partial/active-scoped unique indexes, and add indexes for every foreign key and primary query/pagination sort.
5. **Zero-Data-Loss Operations & Clean Serialization**:
   - **Never** run `migrate reset`, `DROP TABLE`, `TRUNCATE`, or destructive force-pushes on existing data without creating a verified DB backup and getting explicit user confirmation.
   - Never store base64 files/images in DB columns (store object keys/URLs only), keep seed scripts idempotent (`UPSERT`), and serialize 64-bit `BIGINT` IDs as strings in JSON APIs.
```

---

## 3. Messy Database Retrofit Plan (`docs/database-retrofit-plan.md`)

Use this template when cleaning up an existing AI-generated database where tables, fields, and APIs have drifted out of sync:

```markdown
# Existing Database Audit & Safe Convergence Plan (存量乱库治理方案)

## 1. Live Schema Introspection & Drift Audit (只读体检)
- **Schema vs. Live DB Drift**: [Tables/columns present in DB but missing from Git migrations/ORM]
- **Relationship Bugs**: [Missing foreign keys, ambiguous join columns, circular dependencies, dangerous `CASCADE` deletes]
- **Data Integrity Risks**: [Float money columns, plaintext secrets, base64 blobs in columns, inconsistent status strings, non-atomic packed strings, 3NF drift, leaked `deleted_at` rows]
- **API Serialization & Contract Drift (库表与前端接口错位)**: [64-bit `BIGINT` precision loss in JSON, inconsistent `snake_case`/`camelCase` payloads, mismatched enum strings or nullability]
- **Performance & Index Gaps**: [Unindexed foreign keys, full-table scan filters, unstable `OFFSET` pagination]

## 2. Backup, Freeze & Baseline (先备份再止血)
- [ ] Take a verified database dump/backup before running any migration tooling.
- [ ] Export current live DDL into a committed **Baseline Migration** so Git matches reality.
- [ ] Commit Database Guardrails (including ban on `migrate reset` / column drops) to `AGENTS.md`.

## 3. Safe Expand-and-Contract Phases (严禁直接删改线上列)
- **Phase M1 (Additive Only — Zero Downtime/Breakage)**: Add missing indexes, new normalized columns/tables, and constraints (`NOT VALID` / nullable first).
- **Phase M2 (Backfill & Dual-Read/Write)**: Run idempotent backfill script to migrate legacy values (e.g., float money → `amount_cents`, string blob → atomic columns) and verify row counts/checksums.
- **Phase M3 (Switch One Module at a Time)**: Update backend queries/APIs module by module, committing and testing each slice.
- **Phase M4 (Contract)**: Drop deprecated legacy columns/tables only after zero code paths reference them and a backup snapshot is confirmed.
```

---

## 4. Production Topology & Live DB Change Prompts (`Ep32` & `Ep58`)

- **上线前同机混跑 vs. 独立托管云数据库抉择 (`Ep32`)**:
  > “我正准备部署这个项目，先别动任何代码和数据：数据库是跟项目放同一台服务器，还是单独用托管云数据库？请照着真实代码搞清楚存哪些数据；代码里看不出又影响决定的事（数据价值、能接受丢多久数据、能停服多久、预算）一个个用大白话问我，等我答完再给明确结论：现在先混跑（配机外异地备份+恢复演练）还是一开始就拆，以及满足什么条件必须拆。”

- **已上线生产库变更 Step 01 — 只读核对与拆两笔账**:
  > “我要给已上线项目加新功能：[描述]。线上有真实数据，先别改代码也别连生产库。先读文档、迁移记录和代码，审计需不需要动数据库；若需要，先给我脱敏只读查询核对生产真实表结构和老数据现状。核对后把：(1) 表结构怎么改、老数据是否冲突，(2) 存量数据怎么回填、会不会误触发定时任务/发短信/扣款，拆成两笔账写进本轮实施真源文档。”

- **已上线生产库变更 Step 02–04 — 先后顺序、幂等回填彩排与总账对账**:
  > “按确认的实施真源文档：1) 区分兼容改动与破坏性改动，不停服走‘先加后删’双兼容方案，停服则列出暂停全部写入源（含定时任务/队列/支付回调）→排空请求→备份→迁移→发版→恢复的6步清单；2) 刷老数据脚本必须先只读预览行数、分批幂等、写入时核对原值防覆盖用户新改数据，并提供断掉真实支付/短信的测试环境备份恢复彩排步骤；3) 正式执行单写明唯一迁移入口、异常停手条件、严禁混入删库/测试seed命令，并给出金额/库存/权限的全量总账对账SQL与缓存刷新步骤。”
