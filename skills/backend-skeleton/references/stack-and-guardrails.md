# Backend Stack Selection & Production Guardrails

Use this reference in **Stage 1 & Stage 2** to give non-technical users **one decisive, right-sized recommendation** and to bake in critical backend safety rules.

---

## 1. Script vs. Project-Grade Backend Gate

| Need | Right Choice | Why |
| :--- | :--- | :--- |
| Batch rename/clean files, parse Excel/CSV, generate local reports, call 3rd-party API on a timer, compress media | **Single Script / CLI** (usually Python or Node.js) | Zero server ops, zero auth/router boilerplate, immediate value. Do **not** scaffold a web backend. |
| Multi-user login/roles, orders/payments, content publishing & review, admin dashboard, frontend-backend API app | **Project-Grade Backend Skeleton** | Requires server-side business rules, validated data transitions, persistent DB transactions, and stable API contracts. |

---

## 2. Single-Choice Language & Framework Matrix (No Wishy-Washy Menus)

When recommending a stack, pick **ONE** best-fit option based on project context, existing frontend/team skills, and AI code-generation reliability:

| Project Context | Primary Language | Recommended Framework | Category & Why AI Succeeds With It |
| :--- | :--- | :--- | :--- |
| **Full-Stack Web / SaaS with React/Next/Vue Frontend** *(Unified TS stack, lowest cognitive load)* | **Node.js (TypeScript)** | **NestJS** *(complex admin/RBAC/modular SaaS)* **or** **Fastify** *(clean modular API with schema validation)* | **NestJS** enforces strict module/controller/service/guard structure so AI cannot invent random folders; **Fastify** offers built-in JSON Schema validation + clean plugin boundaries for lighter APIs. |
| **AI Application / Data-Heavy SaaS / Rapid Web API** | **Python 3.11+** | **FastAPI** *(API + AI/async services, paired with Pydantic v2 + SQLAlchemy/SQLModel + Alembic)* **or** **Django + DRF / Django Ninja** *(heavy admin/permissions/back-office)* | **FastAPI** auto-validates inputs and generates OpenAPI docs natively from types; **Django** ships auth, ORM, migrations, admin, and permissions out of the box. |
| **High-Throughput Financial Ledger / Real-Time / Memory-Safe Single Binary** | **Rust (2021/2024)** | **Axum** *(paired with Tokio + SQLx + Tower + Serde, layered into `service` / `storage` / `domain` workspace crates)* | Compiler-enforced ownership, fearless concurrency, compile-time/typed SQL (`SQLx`), and native `-F dead_code` / Clippy guardrails prevent null/race bugs in payment, wallet, and high-concurrency systems. |
| **High-Concurrency API / Cloud Service / Single-Binary Deployment** | **Go** | **Gin** or **Echo** *(with explicit standard layout: `cmd/`, `internal/handler`, `service`, `repo`, `middleware`)* | Simple deployment (single static binary), fast startup, explicit error handling; lightweight router requires locking `internal/` layering in `docs/backend-architecture.md` upfront. |
| **Enterprise Internal System / Existing Corporate Java Ecosystem** | **Java 21 (LTS)** | **Spring Boot 3** *(pair with Checkstyle / PMD complexity & unused-code hard gates in Maven/Gradle)* | Mature enterprise standard for complex transactions/integrations. Avoid for small solo Vibe Coding apps unless required by company policy or existing infrastructure. |
| **Traditional Web / Content / Rapid Monolith CRUD** | **PHP 8.2+** | **Laravel** *(pair with PHPStan level 8+ & Pint hard gates)* | Very complete batteries-included framework (auth, queues, ORM, migrations, validation) with strong conventions. |

**Anti-Overengineering & Anti-Slop-Squatting Rules (`Ep10`, `Ep49`, `Ep56`)**:
- **Project Architecture vs. Technical Architecture**: Lock *Project Architecture* early (delivery form, single vs. multi-user, local vs. cloud sync), but keep *Technical Architecture* simple (modular monolith first). Challenge any complex architecture proposal with 3 questions: *(1) What exact current problem do we have? (2) How does this solve it? (3) Who pays the ongoing maintenance cost?*
- **Opinionated > Flexible High-Star**: Flexible unopinionated libraries let AI invent different patterns per chat turn; convention-heavy frameworks constrain AI reliably.
- **Verify Every Package (Prevent "Slop Squatting")**: LLMs hallucinate ~5% of package names (supply-chain Squatting risk). Before adding any dependency, verify its real repo URL, latest release date, permissive commercial license (avoid unexpected AGPL traps), and OpenSSF/OWASP Top 10 hygiene. If an unfamiliar niche SDK is unavoidable, feed its official docs directly and require exact version + chapter citations.

---

## 3. Eight Production Blind Spots to Supplement Automatically

Non-backend users won't ask for these, yet missing them causes severe security holes or frontend integration failures:

1. **Object-Level Ownership Check (Anti-IDOR — BOLA)**:
   - Checking *"is the user logged in?"* (`401`) or *"is role == user?"* (`403`) is **not enough**. Every read/update/delete by ID (`GET /orders/:id`) must scope queries by `user_id` / `workspace_id` in the service/data layer so User A can never access User B's data by guessing an ID.
2. **Transaction Boundaries Belong in the Service Layer**:
   - Multi-table writes (e.g., create order + deduct stock + record coupon usage) must wrap in a single atomic DB transaction at the **business/service layer**, never split across independent auto-committed repository calls.
3. **Log Redaction & `request_id` Correlation**:
   - Every incoming request gets an `X-Request-Id` (generated or forwarded), attached to all log lines and returned in error responses (`request_id`) so any frontend error screenshot maps straight to one backend log trace.
   - **Never** log `password`, `Authorization` headers, cookies, API keys, or raw payment secrets.
4. **CORS, Security Headers & Rate-Limit Hooks**:
   - Configure explicit CORS origins from env (`CORS_ORIGINS`, never wildcard `*` with credentials in production), request body size limits, and reserve rate-limit middleware for sensitive routes (`/auth/login`, `/auth/otp`).
5. **Alignment with `frontend-skeleton` & `database-design` Contracts**:
   - Serialize 64-bit `BIGINT` IDs as `string`, money as integer `*_cents` + `currency` (or exact decimal string), and timestamps as ISO-8601 UTC (`2026-12-20T00:00:00Z`).
   - Standardize **Object Envelope** vs. **Paginated List Envelope** (`items`, `total`, `page`, `page_size` or `next_cursor`) so frontend tables and DTO adapters work uniformly across every module.
6. **HTTP Status vs. Business Error Code Discipline**:
   - Use standard HTTP statuses (`200`, `201`, `400`/`422` validation, `401` unauthenticated, `403` forbidden, `404` not found, `409` conflict, `429` rate-limited, `500` unexpected fault) plus a machine-readable `error.code` (e.g., `AUTH_INVALID_CREDENTIALS`, `ORDER_INSUFFICIENT_STOCK`) and safe user message—never return HTTP `200` with `{ "success": false, "msg": "系统错误" }` unless integrating a legacy protocol that forces it.
7. **External Webhook & Third-Party Timeout Isolation**:
   - Any outbound HTTP call (LLM, payment, SMS, OSS) must enforce an explicit timeout and live in an integration client module—never block inside an open DB transaction while waiting for a slow 3rd-party API.
8. **OpenAPI / Self-Documenting Contract**:
   - Where the framework supports it natively (e.g., FastAPI `/docs`, NestJS `@nestjs/swagger`, Fastify Swagger), enable live API schema generation so frontend DTO types stay provably in sync.
9. **File Uploads & AI/SSE Streaming Protocols (Non-JSON Endpoints)**:
   - **File Uploads**: Enforce strict max file size limits, validate actual file magic bytes / MIME allowlists (never trust raw user filenames or allow path traversal `../`), rename to UUID/hash storage keys in object storage or isolated non-executable upload folders, and store only metadata + key in the DB.
   - **SSE / AI Streaming (`text/event-stream`)**: Standardize typed events (`meta` with `request_id` → `delta` chunks → `done` summary, plus `error` event on mid-stream failure because HTTP `200` headers are already sent!), disable proxy buffering (`X-Accel-Buffering: no`), and abort upstream LLM calls immediately when the client disconnects.
