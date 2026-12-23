# Backend Architecture, SSOT & Retrofit Templates

Use Template 1 in **Stage 1** (before coding), Templates 2 & 3 in **Stage 3 Step 7** (after verification passes), and Template 4 when rescuing a messy existing backend.

---

## 1. Backend Architecture Design Document (`docs/backend-architecture.md`)

```markdown
# Backend Architecture Design Document

## 1. Business Boundaries & Core Responsibilities
- **Project Type**: [e.g., Multi-user SaaS / E-Commerce / Internal Admin]
- **Backend-Enforced Business Rules** (Never trusted to frontend):
  - [e.g., Account status & RBAC checks, order price/stock calculation, state machine transitions]
- **Planned API Boundary Overview**:
  | Module | Endpoint Purpose | Tables Read/Written | Auth Level | Key Business Validations |
  | :--- | :--- | :--- | :--- | :--- |
  | `auth` | Login / Session | `users` | Public | Rate limit, active account check, password hash verify |
  | `orders` | Create Order | `orders`, `products` | User (Owner) | Stock check, server-side price calc, atomic transaction |

## 2. Locked Language & Framework (Single Choice)
- **Chosen Language & Runtime**: [e.g., Python 3.12 / Node.js 22 TypeScript / Go 1.24]
- **Chosen Framework**: [e.g., FastAPI / NestJS / Gin]
- **Why Chosen**: [Fit for project scale, DB ecosystem, team/AI familiarity]
- **Why Alternatives Were Rejected**: [Prevent mid-project stack switching]
- **Complexity Check**: Confirmed right-sized (no premature microservices/heavy ceremonial stacks).

## 3. Framework-First & Engineering Standards
- **Language Conventions**: [Dependency tool, typing/linting, env config loader, test runner]
- **Framework Native Capabilities Reused**: [Routing, validation, middleware/guards, DI, exception handling, OpenAPI]
- **Extra Libraries/SDKs Required**: [ORM/migration tool, auth/JWT library, structured logger]
- **Maximize Framework Reuse Rule**: Native framework mechanisms win; custom wrappers require explicit justification here.

## 4. Directory Constraints & Layering
- **Request Entry → Validation/Auth → Business Rules (Transactions) → Data Access**:
  - `[dir]` *(Framework standard / Custom)*: Role, allowed files, forbidden files.
- **New Module Convention**: Exact steps/files required when adding any new business module later.

## 5. Unified API Envelope, Status & Error Rules
- **Object Success (`200`/`201`)**: `{ "data": { ... }, "request_id": "..." }`
- **Paginated List Success (`200`)**: `{ "data": { "items": [...], "total": 0, "page": 1, "page_size": 20 }, "request_id": "..." }`
- **Error Envelope (`4xx`/`5xx`)**: `{ "error": { "code": "DOMAIN_REASON", "message": "Safe text", "details": [] }, "request_id": "..." }`
- **Frontend/DB Serialization Alignment**: `BIGINT` IDs as `string`, money as integer `*_cents` + `currency`, UTC ISO-8601 timestamps.

## 6. Auth Entry, Database Access & Logging Rules
- **Auth & Ownership**: Auth middleware location + mandatory service-level ownership (`user_id`/`workspace_id`) scoping.
- **DB Connection & Transactions**: Pool initialization, health check, transaction boundary location.
- **Structured Logging**: `request_id` injection, sensitive field redaction (`password`, `token`, `secret`).
```

---

## 2. Backend Implementation Source-of-Truth (`docs/backend-ssot.md`)

Created **after Stage 3 verification passes**—contains verified facts and evidence, not plans:

```markdown
# Backend Architecture Implementation SSOT (后端架构实施真源文档)

> Verified baseline for all backend feature development. Any change to stack, directory layout, response envelopes, error codes, or core dependencies requires stating the reason and updating this file first.

## 1. Locked Stack & Maximize-Framework-Reuse Boundary
- **Language / Framework**: [...]
- **Framework-Native Mechanisms (Must Reuse)**: [...]
- **Approved Custom Wrappers (Do Not Add Speculative Wrappers)**: [...]

## 2. Verified Directory Responsibility Table
| Directory | Origin | Primary Responsibility | Allowed | Forbidden | Example File |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `...` | Framework / Custom | `...` | `...` | `...` | `...` |

## 3. Standard Module Blueprint (How Every New Feature Must Be Added)
1. Entry & route registration: `[path]`
2. DTO / parameter validation & auth guard: `[path]`
3. Business rules & transaction boundary: `[path]`
4. Data access / repository: `[path]`

## 4. Verified API Response & Error Contracts (11 Scenarios)
- Enforced by: `[exact middleware/filter/helper file paths]`
- [Include concise verified JSON shapes for paginated list, empty list, single object, mutation `201`/`200`, and `400`/`401`/`403`/`404`/`500` errors]

## 5. Fixed Runtime Evidence Pack (Do Not Re-Guess Commands)
- **Install**: `[exact command]`
- **Start Dev / Prod**: `[exact command]` (Port: `[port]`)
- **Health Check**: `[curl command]` → `[verified output]`
- **Config & Env**: Loaded in `[file]`, template at `.env.example`
- **Database Entry & Verification**: `[file & verified command]`
- **Logs Location & Format**: `[stdout/file + request_id field]`
```

---

## 3. Slim `AGENTS.md` / `GEMINI.md` Pointer Snippet (保持宪法精简，引用真源文档)

Add **only** this concise high-level rule to the root `AGENTS.md` (or `GEMINI.md`) so it never bloats as the codebase grows:

```markdown
## Backend Architecture Governance (SSOT Pointer)

1. **Read SSOT First**: Before adding or modifying any backend endpoint, service, middleware, or dependency, read and strictly follow [docs/backend-ssot.md](docs/backend-ssot.md).
2. **Enforce Verified Boundaries**: Respect the directory responsibility table, 4-layer separation (Entry → Validation/Auth → Business Service/Transaction → Data Access), unified list/object/error JSON envelopes, `request_id` logging, and fixed startup commands in [docs/backend-ssot.md](docs/backend-ssot.md).
3. **Maximize Framework Reuse & No Silent Drift**: Prefer native framework mechanisms for HTTP status codes, validation, routing, middleware, DI, and error handling. Never switch frameworks, alter directory structure, invent ad-hoc response shapes, or add core dependencies without first explaining why to the user and updating [docs/backend-ssot.md](docs/backend-ssot.md).
4. **Server-Side Security Floor**: Enforce business rules, state transitions, and object-level ownership (`user_id`/`workspace_id`) on the backend; never trust frontend checks or hardcode secrets/URLs.
```

---

## 4. Messy Backend Retrofit Plan (`docs/backend-retrofit-plan.md`)

Use when rescuing an existing backend where *"一个小功能要改很多轮，改好一个地方又影响另一个地方"*:

```markdown
# Existing Backend Audit & Strangler Convergence Plan (存量后端治理方案)

## 1. Read-Only Architecture & Risk Audit
- **Layering Violations**: [Routes mixing HTTP parsing, business rules, and raw DB queries in single mega-functions]
- **API Envelope Drift**: [Inconsistent list/object JSON formats, HTTP `200` hiding errors, raw stack leaks]
- **Security & Config Gaps**: [Missing auth/ownership IDOR checks, hardcoded secrets/ports, unredacted logs]
- **Runtime Uncertainty**: [Ambiguous start commands, missing `/health` or `.env.example`]

## 2. Phase B1: Freeze Runtime & Non-Breaking Global Guardrails
- [ ] Verify current boot command, add `/health` + `.env.example`, and lock baseline in `docs/backend-ssot.md`.
- [ ] Add `AGENTS.md` SSOT pointer rule immediately so all **new** endpoints follow clean layering.
- [ ] Mount non-breaking global `request_id` logger, unhandled exception boundary, and standard response helpers → Git Commit.

## 3. Phase B2: Module-by-Module Strangler Refactor (严禁一次性全量重写)
- Ordered queue (lowest-risk module first): `[Module A] → [Module B] → [Module C]`
- Per-module checklist:
  1. Record smoke test / sample HTTP request-response for existing endpoints.
  2. Extract business rules & transactions into service layer and DB queries into data layer without breaking existing frontend contract (or coordinate adapter update in `frontend-skeleton`).
  3. Verify smoke tests pass → Git Commit before touching the next module.
```
