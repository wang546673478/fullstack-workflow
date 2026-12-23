---
name: backend-skeleton
description: Establishes backend business boundaries, single-stack language/framework selection, architecture design docs, a runnable 4-line backend skeleton, and a 7-step evidence-based architecture acceptance & Source-of-Truth (SSOT) sign-off before writing business APIs—plus safe retrofitting for messy backends. Use when starting or structuring a backend, choosing Node.js/Python/Go/Java frameworks, building API/error/auth/logging foundations, auditing or accepting an AI-built backend, or when the user mentions "要不要后端", "后端骨架", "后端架构验收", or "后端越写越难改/改一处坏一处".
---

# Backend Skeleton & Verification (后端边界、骨架搭建与证据化验收)

Never jump straight into coding `POST /login` or `POST /orders`. Without explicit business boundaries and framework rules, AI invents a different structure, error format, and DB access style per endpoint.

*Full-Stack Pipeline (`fullstack-workflow`)*: Align business boundaries with `docs/project-charter.md` (`project-kickoff`), UI flows (`frontend-skeleton`), and committed schema (`database-design`). After Stage 3 SSOT verification passes, switch frontend mocks to live endpoints one vertical slice per Git commit.

## Stage 1: Business Boundaries & Single-Choice Stack Lock (先问业务边界，不写代码)

1. **Script vs. Project Gate**: If the task is batch file/Excel processing, scraping, or a cron utility, write a **standalone script**—do not over-engineer a web backend. Proceed below only for **project-grade backends** (business rules, data flow validation, multi-endpoint API collaboration).
2. **Map Backend Business Boundaries First**: Before touching code, derive from existing frontend flows, DB schema, or product specs:
   - Core business rules & state judgments that **must** live on the backend (never trust frontend checks).
   - Required API inventory & **Contract Consumer Map**: tables read/written, input validation, auth/admin level, **all downstream callers** (web UI, mobile/mini-program, SDKs, crons, external webhooks), idempotency/retry rules, and failure cases per endpoint.
3. **Recommend ONE Language + ONE Batteries-Included Framework**:
   - Give **one primary recommendation** (no multiple-choice menus; prevent stack oscillation) using [references/stack-and-guardrails.md](references/stack-and-guardrails.md), explaining *why chosen*, *why alternatives were rejected*, commercial license suitability, and *exact trigger conditions for ever re-evaluating the stack*.
   - **Convention Over Flexibility (`Ep49`, `Ep56`)**: Unopinionated "flexible" frameworks are an anti-pattern for solo Vibe Coding—prefer **mature, opinionated frameworks** (**Maximize Framework Reuse**). Reject complex technical architectures (microservices, event buses) unless they pass the 3 necessity questions, and verify every 3rd-party package against **Slop Squatting** (hallucinated package names), maintenance activity, OpenSSF criteria, and official docs.
4. **Persist Backend Architecture Design Doc**: Write decisions into `docs/backend-architecture.md` ([references/templates.md](references/templates.md)) and pause for user confirmation before coding.

## Stage 2: Build Minimal Runnable Skeleton Across 4 Lines (只搭四条线，不写完整业务)

Strictly implement `docs/backend-architecture.md`—explain directory origins (framework-standard vs. custom) first, then wire **only the 4 foundation lines**:
1. **Startup Line (启动线)**: Entry point, fail-fast env config loader + `.env.example` (zero hardcoded ports/DB URLs/secrets), CORS config, graceful shutdown, and `GET /health` (liveness + DB readiness).
2. **Interface Line (接口线)**: Framework-idiomatic route grouping (`/api/v1`), standard HTTP status codes, and unified JSON envelopes covering **both** object responses and paginated list responses (`items` + pagination metadata) plus unified failure responses (`400`/`401`/`403`/`404`/`409`/`422`/`500`) aligned with `frontend-skeleton` adapters (plus standardized file-upload size/MIME guards and SSE streaming `delta`/`error`/`done` protocols from [references/stack-and-guardrails.md](references/stack-and-guardrails.md) when applicable).
3. **Business Layering Line (业务分层线)**: Clear separation of **Request Entry → Input/Auth Validation → Business Rules (with DB transaction boundary) → Data Access** using the framework's native idiom (e.g., Controller/Service/Repository, Router/Service/CRUD, or Handler/Store)—never dump HTTP, business checks, and SQL into one handler.
4. **Operations & Executable Guardrail Line (运维与硬门禁线)**: Structured logging with `request_id` (redacting passwords/tokens), global exception boundary (never leak raw stack traces/SQL to clients), verified DB pool connection, auth/permission middleware placeholder, `README.md` run commands, and **100% OSS hard guardrails** (`scan_repo_context.py --verify-ready` = `exit 0`: hard-block control-flow nesting depth `> 4` and cognitive complexity `> 20` at `ERROR` / `-F` level instead of arbitrary 500L file / 150L function caps—files `≤ 800L` free, `> 1200L` god-file cap; compiler-native `-F dead_code -F unused_imports` / `ruff --ignore-noqa` banning both crate- and item-level `#[allow(dead_code)]` / `# noqa`; symmetric `.ls-lint.yml` top-level folder whitelists across all backend crates/packages; zero-definition forwarding-shell block; whole-repo `ast-grep` SQL isolation; and `cargo-modules --acyclic` / `tach` domain DAG).

## Stage 3: 7-Step Evidence-Based Acceptance & SSOT Sign-Off (不听口头“已完成”，只看证据)

Never accept *"后端搭好了"* without proof. Run the full **7-Step Verification Protocol** in [references/verification-protocol.md](references/verification-protocol.md) (**no evidence = `UNVERIFIED`**, never *"basically done"*):
1. **Rule-to-Evidence Audit**: Map every rule to its exact file, command, and actual output.
2. **Directory Responsibility Table**: One clear role per folder, *"what belongs / what is forbidden"*, and framework vs. custom origin.
3. **Minimal Module Dry-Run (No Business Code)**: Trace exact file list and call path for a hypothetical feature to prove layering holds.
4. **11 Concrete JSON Response Samples**: Actual HTTP status + JSON payloads + handler location for list, detail, create, update, delete, empty list, `400`, `401`, `403`, `404`, and `500`.
5. **Framework Reuse vs. Custom Wrapper Audit**: Delete unused "premature abstractions" that duplicate native framework features.
6. **Runtime Evidence Pack**: Executed install/start commands, port, `/health` output, `.env.example` check, live DB ping result, and real request + error log snippets.
7. **Sign-Off & Slim `AGENTS.md` Pointer**: Output the pass/fail gate table. Once passed, finalize `docs/backend-ssot.md` (Implementation Source of Truth), add a **concise pointer rule** in `AGENTS.md` / `GEMINI.md` referencing `docs/backend-ssot.md` (keep `AGENTS.md` lean!), and create a **Git commit checkpoint** (`chore: bootstrap and verify backend skeleton`) before writing business modules.

## Retrofitting a Messy Backend (存量后端“越写越难改/改一处坏一处”治理)

When an existing backend has tangled handlers, inconsistent JSON responses, or fragile side effects, **never rewrite the whole server at once**:
1. **Read-Only Audit**: Inventory mixed response formats, SQL-in-handlers, missing auth/ownership checks, hardcoded configs, and silent error swallows ([references/templates.md](references/templates.md)).
2. **Freeze & Baseline Runtime Pack**: Lock current run commands/env into `docs/backend-ssot.md` and add the `AGENTS.md` pointer rule immediately so new endpoints stop adding chaos.
3. **Unified Middleware & Strangler Extraction**: Land non-breaking global `request_id` logging, global error handler, and shared response helpers first (commit checkpoint), then refactor **one business module per Git commit** (adding characterization smoke tests before untangling its handler → service → data layers).
