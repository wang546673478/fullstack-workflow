# Database Engine Selection & Field Engineering Standards

Use this reference during **Steps 3–5** to give non-specialist users clear defaults and prevent common AI database bugs.

---

## 1. Engine & Cache Selection Matrix

| Scenario | Recommended Primary DB | Add Redis? | Local Dev vs. Production Guidance |
| :--- | :--- | :--- | :--- |
| **SaaS / Web App / AI Platform / Admin Panel** | **PostgreSQL** *(preferred for JSONB, partial indexes, strict types)* or **MySQL 8+** | **No** initially; add only when OTP/session TTL, queues, rate limiting, or hot-read bottlenecks exist | Local: Docker Compose single container (or local service); Prod: Managed cloud RDS/Postgres with automated backups. |
| **E-Commerce / Order / Booking / Ledger System** | **PostgreSQL** or **MySQL 8+ (InnoDB)** with ACID transactions | Optional for inventory locks, delayed order-expiry queues, or rate limits | Strict transactional isolation; automated daily backups + point-in-time recovery. |
| **Desktop App / Browser Extension Backend / Local CLI Tool** | **SQLite** (WAL mode enabled) | **No** | Single embedded `.db` file; still manage schema changes via numbered SQL/ORM migrations. |

---

## 2. Standard Column & Naming Conventions

- **Identifier Style**: Lowercase English `snake_case` for table names (plural or consistent project convention, e.g., `users`, `order_items`) and column names (`user_id`, `created_at`, `last_login_ip`). Avoid reserved SQL keywords (`order`, `user`, `group` → prefer `orders`, `users`, `user_groups`).
- **Standard Lifecycle Columns**:
  - `id`: `BIGINT` auto-increment / identity, or time-ordered `UUIDv7` / `ULID` (avoid random `UUIDv4` as clustered B-tree PK on write-heavy MySQL tables).
  - `created_at`: `TIMESTAMPTZ` (UTC), `NOT NULL DEFAULT CURRENT_TIMESTAMP`.
  - `updated_at`: `TIMESTAMPTZ` (UTC), `NOT NULL`, auto-updated by ORM hook or DB trigger.
  - `deleted_at`: `TIMESTAMPTZ NULL` — add **only** on tables where physical deletion breaks auditability or history (`orders`, `payments`, `invoices`, `users`, `content`). Ephemeral join rows or session tokens can use hard delete.

---

## 3. Critical Pitfall Guardrails (Recording + Engineering Supplements)

### A. Secrets & Authentication
- Never store plaintext passwords or reversible encrypted passwords. Store `password_hash` (`VARCHAR(255)`, Argon2id or bcrypt).
- API keys / refresh tokens stored in DB should store a cryptographic hash + short display prefix (`key_prefix`), never raw long-lived secrets when avoidable.

### B. Money, Quantities & Precision
- **Absolute Ban**: Never use `FLOAT`, `REAL`, or `DOUBLE` for money, exchange rates, or fee percentages (`0.1 + 0.2 != 0.3`).
- **Option 1 (Preferred for standard currencies)**: `BIGINT` in minor units (`amount_cents`, e.g., `1990` = ¥19.90 / $19.90) + `currency CHAR(3) NOT NULL DEFAULT 'CNY'`.
- **Option 2 (Multi-decimal / crypto / tax rates)**: `NUMERIC(18, 4)` or `DECIMAL(19, 4)` with explicit scale documented in the schema plan.

### C. Explicit State Machines (No Ad-Hoc Strings)
- Define exact allowed values for every `status` / `type` column (e.g., `pending_payment`, `paid`, `fulfilled`, `cancelled`, `refunded`) via `CHECK` constraints, DB enums, or strict ORM enum constants.
- Document valid transitions and record companion timestamps where audit matters (`paid_at`, `cancelled_at`).

### D. Ten High-Frequency Blind Spots to Supplement Automatically
Non-backend users rarely mention these, so check them proactively on every schema:

1. **Baseline & Pagination Indexes (Prevent Slow Queries Early)**:
   - PostgreSQL does **not** automatically index foreign key columns—explicitly index every FK (`idx_orders_user_id`).
   - Add composite indexes with deterministic tie-breakers (`(user_id, created_at DESC, id DESC)`, `(status, created_at DESC)`) so list pagination stays fast and never duplicates/skips rows with identical timestamps.
2. **Soft-Delete + `UNIQUE` Collision & Leaked Deleted Rows**:
   - Plain `UNIQUE (email)` breaks when a soft-deleted user (`deleted_at IS NOT NULL`) re-registers with the same email. Use partial unique indexes in PostgreSQL (`WHERE deleted_at IS NULL`) or active-marker composite unique keys in MySQL.
   - Centralize `WHERE deleted_at IS NULL` in repository/ORM helpers so soft-deleted records never leak into list counts, joins, or login queries.
3. **Safe Foreign Key `ON DELETE` Policy**:
   - Never default to `ON DELETE CASCADE` on core business or financial tables (`users` → `orders`, `payments`). Use `ON DELETE RESTRICT` so historical transactions can never be wiped accidentally. Use `CASCADE` only for strictly owned child sub-items with no independent lifecycle.
4. **Public ID vs. Internal Primary Key & JS `BIGINT` Precision**:
   - Keep sequential `id` internal when enumeration leaks business volume (`/orders/1042`); expose an indexed `order_no` / `public_id` to URLs.
   - **Frontend Contract Rule**: JavaScript `Number.MAX_SAFE_INTEGER` is `2^53 - 1`; 64-bit `BIGINT` / Snowflake IDs silently corrupt in browser `JSON.parse` unless serialized as `string` in API responses!
5. **Idempotency & Concurrency Protection**:
   - Payment callbacks, bookings, wallet ledger entries, and order creations must carry a `UNIQUE` `idempotency_key` / `external_txn_id` (and `SELECT ... FOR UPDATE` or `version INT` optimistic locking on balance/stock deductions) so retries and double-clicks never duplicate writes or cause negative inventory.
6. **Multi-Tenant / Workspace Isolation Check**:
   - For any B2B or team SaaS, ask upfront whether records belong to an individual `user_id` or a shared `workspace_id` / `tenant_id`. Retrofitting `workspace_id` across 20 tables later is a painful rewrite.
7. **No Binary / Base64 Blobs in Relational Columns**:
   - Never store base64 images, avatars, PDFs, audio, or multi-megabyte raw logs inside `TEXT`/`BYTEA` columns (bloats pages and kills table scan/backup speed). Store object-storage keys/URLs + lightweight metadata (`file_key`, `mime_type`, `size_bytes`).
8. **Idempotent Two-Tier Seed Strategy**:
   - Split seeds into **System Bootstrap Seeds** (roles, permissions, system configs—safe for production, strictly idempotent via `ON CONFLICT DO NOTHING` / `upsert`) and **Dev Sample Fixtures** (demo users/orders—gated to local/test environments only).
9. **Absolute Ban on Silent Destructive Migration Resets**:
   - When a migration conflicts during AI coding, **never** run `prisma migrate reset`, `drizzle-kit push` with column drops, `DROP SCHEMA`, or `TRUNCATE` automatically. Fix forward with a new migration or back up and ask the user explicitly.
10. **DB → Frontend DTO Contract Alignment**:
    - Document one canonical API serialization rule for money (`amount_cents` integer vs. formatted string), timestamps (ISO-8601 UTC `2026-12-20T00:00:00Z`), and `snake_case` vs. `camelCase` so `frontend-skeleton` service adapters map fields cleanly in one place.
