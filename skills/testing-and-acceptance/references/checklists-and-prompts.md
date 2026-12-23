# Testing, Tombstone Cleanup & 4-Gate Release Prompts

Use these checklists and creator-distilled prompts across **Stages 1–4** of `testing-and-acceptance`.

---

## 1. 12-Point Pre-Launch Master Self-Check (`Ep31`)

Verify and report status (`PASS` / `FAIL` / `UNVERIFIED`) with concrete evidence before first launch:
1. **Dev vs. Prod Complete Separation**: Separate DB, separate API keys, separate domain/URLs (single codebase reading `.env`).
2. **Production `Debug Mode` OFF**: Stack traces, SQL errors, and internal paths never render to end users.
3. **Zero Hardcoded Secrets**: No DB passwords, JWT secrets, admin passwords, or 3rd-party keys in source or Git history.
4. **Formal Regression Suite 100% Green**: Executed on the locked release Commit SHA with zero unexplained skips.
5. **Tombstone Code Purged**: Unauthenticated temp/seed routes, debug `console.log`/`print`, and one-off scripts removed.
6. **Production DB Clean**: Zero leftover fake test users, orders, or dirty dev records in production tables.
7. **Anti-IDOR & Injection Verified**: 3-State Anti-IDOR and parameterized query checks passed via direct API calls.
8. **Response Payload Scrubbed**: API responses never leak `password_hash`, internal tokens, or other users' phone/PII.
9. **Rate Limiting Active**: Login, SMS/OTP, registration, and order creation protected against high-frequency brute-force/spam.
10. **4-Field Operational Audit Logs Planted**: Login, password change, order, payment, and permission mutations log `(1) When, (2) Who, (3) What action, (4) Success/Failure + reason` with **zero** plaintext secrets/passwords.
11. **Media on Object Storage (OSS/S3)**: Heavy user images/audio/video stored in OSS/S3 (not local server disk or DB blobs).
12. **Cross-Browser & Mobile Viewport Check**: Main flows tested on desktop + mobile browsers without laggy animation bloat.

---

## 2. Ready-to-Use Testing, Cleanup & Release Gate Prompts

### A. Risk-Prioritized Tests & Anti-Fake-Test Fault Injection (`Ep29`)
- **Lock High-Risk Test Scope & 3 Categories**:
  > “请按业务重要性列出当前后端哪些功能一旦出错会影响**资金、权限、数据**，优先为这些高风险功能设计三类测试：1. 正常且计算/数据库结果完全正确（不要只看返回200）；2. 边界值（0、负数、超大值、最后一件库存并发临界）；3. 异常与非法输入。做成一个一条命令可自动运行的回归测试集。”
- **Catch Fake Green Tests via Deliberate Fault Injection**:
  > “请检查当前测试是否真实有效：逐个说明验证了什么业务结果、是否真正调用了被测逻辑。然后请你**故意在业务代码里制造一个错误**（比如把金额故意算错），重跑测试确认它立刻变红报错，验证完再改回来。如果代码改错了测试还亮绿灯，说明是假测试，必须重写。”

### B. Tombstone Code Cleanup & Constitution Rule (`Ep30`)
- **Global Tombstone Sweep (List First, Protect 2 Redlines)**:
  > “请全局排查项目里遗留的‘墓碑代码’：一次性临时测试、调试打印、**无权限校验的临时测试/造数接口**、写死的假数据、一次性脚本。按文件列出用途和删留建议，**先发清单等我确认再删**。严禁误删两样东西：1. 长期保留的正式回归测试；2. 关键业务（登录/下单/支付/权限）上用于线上排障的运行日志。删完后重跑一遍正式回归测试证明功能完好。”

### C. 4-Gate Live Release Acceptance (`Ep61`)
- **Gate 1 — Lock Git SHA, Audit Test Diffs & Expose Mocks**:
  > “开始发版前验收，先别动生产环境。先把本轮改动提交干净，记录待验 Git 提交号。在该提交上重跑全部测试，贴出命令与完整原始输出（总数/通过/失败/跳过），附上本轮测试文件的 `git diff`（严禁靠删测试、标 `skip` 或放宽判断凑绿灯），并列出所有用了 Mock 测试替身的外部服务或数据库环节。”
- **Gate 2 — Real Test-DB Persistence & 3-State Anti-IDOR**:
  > “在连接真实测试数据库的测试环境里，列出实操验收清单（含正常流程、脏数据/混合失败分支、受波及老功能，以及**重启服务换浏览器/设备复查数据与上传文件未丢失**的步骤）。同时配合我执行**三态防越权实测**：1. 退出登录直访页面与裸调接口；2. 普通窗口账号 A 建私有数据，无痕窗口账号 B（勿开两个同浏览器无痕窗口共享会话！）尝试查、改、删 A 的数据及越权调管理员接口；3. 直接用未登录、账号 B 凭证裸调后端查/改/删/管理接口，贴出真实状态码与脱敏返回。”
- **Gate 3 & 4 — 3-Table Evidence Triage & Verify-to-Release Lock**:
  > “把所有验收项按**已通过（附真实输出/库表变化证据）、失败、未验证（仅跑过 Mock、含 `skipped` 跳过用例或缺条件实测，严禁混充通过）**汇成三张表，并附上双向收敛核查（有无漏做、半截改动、与需求矛盾、**无需求依据的野生代码改动**、或测试后又改动文件导致 SHA 失效）。若排除非核心未验证项，必须同时关掉页面入口、后端接口与定时任务并锁定新提交号重验主干。发版前核对待发提交号与验收提交号完全一致、核对平台推正式是否重新构建及正式环境变量完备性（勿打印真实密钥）、核实回退规则与数据兼容性；上线后用专用测试账号验版本与核心链路（严禁触碰真实用户扣款/群发通知），观察错误日志稳定后打正式版 Git Tag 并归档文档。”

---

## 3. Tier-2 Independent Adversarial Reviewer Prompt (高危改动“写审分离”独立子代理提示词)

Use `invoke_subagent` (`research` or `self`) on high-risk money, billing, crypto, stock, RBAC, or live DB migration diffs—pass **only** the Spec/SSOT, `git diff`, and touched files (omit the writer's self-summary):

> “你现在担任独立挑刺验房师（Adversarial Grader — 必须显式使用 `Model: \"pro\"` 切断原会话思维惯性，实跑只读门禁命令 `scan_repo_context.py --verify-ready` 与 `pre_commit_gate.py --diff-range <base>..HEAD` 并核验真实退出码）。**假设这段代码上线后会出事故**，请仅依据原始需求/实施真源规格（Spec）、`docs/vision.md`（若有）、`git diff` 与被修改源码，逐项排查：1) 架构漏洞与并发竞态（幂等锁、资金/库存原子性、回调重放、Port 依赖漏注入）；2) 盯护栏偷懒与假重构（`--verify-ready` 未达 `exit 0` 或空壳配置欺骗、把 `error`/`-F` 降级为 `warn`/`-W`、偷加 `#[allow]`/`#[expect]`/`biome-ignore`/`@ts-ignore`/`oxlint-disable`/`# noqa`、纯 `pub use`/`export from` 或 1 行伪变量零定义转发薄壳、源码根未用正则锁死 `.ls-lint.yml` 顶层目录白名单、按行数机械切分的 `*[-_]part1`/`*[-_]remaining`/`*[-_]supplement`、跨域循环依赖、以及 `lychee --offline` 文档/`AGENTS.md` 死链）；3) 嵌套复杂度与复用违规（函数内控制流嵌套 `> 4` 层［`clippy.toml = 6`］、认知复杂度普通逻辑 `> 20` / `.tsx` 与 Rust `> 30`、未引用仓库已有函数而重复造轮子）；4) 测试有效性（是否靠 AI 伪单测自证或旁路报错假绿灯，缺乏真实 E2E 闭环，或含非零 `skipped`/`ignored`）；5) 无规格依据的野生改动。只输出实跑命令真实退出码与有代码行号支撑的缺陷阻塞结论。”
