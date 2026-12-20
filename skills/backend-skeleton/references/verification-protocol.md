# 7-Step Evidence-Based Backend Verification Protocol (后端架构证据化验收手册)

Use this protocol in **Stage 3** (after scaffolding a backend skeleton, or when the user asks to audit/accept an existing AI-built backend).

## Golden Acceptance Rules
1. **3-Layer Evidence Audit (`Ep56` — Ban "行业最佳实践" Excuses)**: Every architectural choice and check requires:
   - **Source Evidence**: Exact official doc name, version, URL & section—or exact project requirement + explicit trade-off (what was sacrificed vs. gained). Never accept vague *"industry best practice"*.
   - **Implementation Evidence**: Exact file path/line implementing the rule + scan confirming zero violations elsewhere.
   - **Result Evidence**: Executed commands, real sample payloads, and actual logs.
2. **Strict Honesty Gate**: Any item not actually executed or missing concrete proof **must** be marked `UNVERIFIED (未验证)`—never `基本完成` or `理论上可行`.
3. **Plain-Language Translation**: Explain every architectural finding in plain, intuitive terms a non-technical product owner can judge without reading raw source code.

---

## Step 1: Rule-to-Evidence Audit (规则与证据对齐)
Audit the codebase against `docs/backend-architecture.md` (and product business docs). For every rule, report:
- **Rule Source** (which section of architecture doc / framework convention)
- **Code Location** (exact file path)
- **Verification Method** (command or test run)
- **Actual Result** & **Status** (`PASS` / `FAIL` / `UNVERIFIED`)

## Step 2: Directory Responsibility Table (目录责任表)
Do not reward directory bloat; verify crisp single-responsibility boundaries. Output one table with columns:
`| Directory | Origin (Framework Standard vs. Project Custom) | Primary Responsibility | Allowed Here | Forbidden Here | Example File |`
And explicitly answer in plain text for the current framework:
- Where do HTTP requests enter?
- Where does input validation happen?
- Where does auth/permission verification happen?
- Where do business rules & DB transactions live?
- Where does database read/write happen?
- Where does global error formatting happen?

**Fail Condition**: Two folders share vague *"handles business logic"*, or handlers directly run raw DB queries / read hardcoded secrets.

## Step 3: Minimal Module Dry-Run — No Business Code (最小模块演练)
Prove future features will follow the same structure **without writing full business code**. Pick one representative domain slice (e.g., *"create & list bookmarks/orders"*) and output **only**:
1. Exact files to add or touch (with target directories matching Step 2).
2. Request call chain: `Entry Route → Auth/Input Check → Business Service → Data Access → Unified Response / Global Error Handler`.

**Fail Condition**: The dry-run puts validation, business logic, and SQL inside one route file or invents folders absent from Step 2.

## Step 4: 11 Concrete JSON Response Samples (11 类接口响应实证)
Never accept *"统一了成功与失败返回"* in abstract words. Produce actual HTTP status codes, JSON examples, and the exact middleware/helper file enforcing them for all **11 mandatory scenarios**:

**Success Scenarios (Distinguish List vs. Object!)**:
1. **Paginated List Success** (`200` — array `items` + `total`/`page`/`page_size` metadata)
2. **Empty List Success** (`200` — `items: []`, `total: 0`, never `null` or `404`)
3. **Single Object Detail Success** (`200`)
4. **Create Success** (`201` — returns created resource/ID)
5. **Update Success** (`200` — returns updated resource)
6. **Delete Success** (`200` with confirmation envelope or `204`)

**Failure Scenarios (Standard HTTP Status + Documented Error Code Format)**:
7. **Validation / Parameter Error** (`400` or `422` — field-level reason + `request_id`)
8. **Unauthenticated** (`401`)
9. **Forbidden / No Permission** (`403`)
10. **Resource Not Found** (`404`)
11. **Unexpected System Exception** (`500` — generic safe message + `request_id`, zero stack/SQL leak)

## Step 5: Framework Reuse vs. Custom Wrapper Audit (框架复用与封装边界审查)
List side by side:
- **Directly Reused Framework Capabilities**: (routing, DI, validation, HTTP status exceptions, middleware, ORM/pool, logger)
- **Project Custom Wrappers**: For each wrapper, answer: *What concrete problem does it solve right now? What breaks if removed? Is it premature "show-off" abstraction?*
- **Action**: Strip unused speculative wrappers before freezing the skeleton.

## Step 6: Fixed Runtime Evidence Pack (固定运行证据包)
Execute and record real outputs so future AI turns never waste context guessing how to boot or debug the server:
1. Dependency install command & result
2. Server start command & bound port
3. Health-check command (`curl /health`) & real JSON output
4. Config loader file path & `.env.example` completeness check
5. Live database connection check method & actual pass output
6. Real captured **request log line** (showing timestamp, method, path, status, latency, `request_id`)
7. Real captured **error log line** (showing server-side detail + `request_id` while client receives safe JSON)

## Step 7: Final Gate Table, `docs/backend-ssot.md` & Slim `AGENTS.md` Pointer (验收收口与真源固化)
1. **Final Summary Gate Table** (no rambling repetition):
   `| Check Item | Status (PASS / FAIL / UNVERIFIED) | Evidence Location | Gap / Next Action | Blocks Business Coding? |`
   End with one explicit verdict: **`READY FOR BUSINESS MODULES`** or **`BLOCKED — FIX ITEMS FIRST`**.
2. **Generate `docs/backend-ssot.md` (后端架构实施真源文档)**: Once all blocking items pass, consolidate the verified stack, directory responsibility table, 11 response contracts, framework reuse boundaries, and fixed runtime evidence pack into `docs/backend-ssot.md` ([templates.md](templates.md)).
3. **Keep `AGENTS.md` Lean (Pointer Pattern)**: Do **not** bloat `AGENTS.md` with 300 lines of backend details. Insert the short high-level pointer rule from [templates.md](templates.md) instructing the agent to read and obey `docs/backend-ssot.md` before any backend task.
4. **Git Checkpoint**: Commit the verified baseline (`chore: bootstrap and verify backend skeleton`) before starting business endpoints.
