# Product Discovery & Blind-Spot Playbook

Use this playbook during **Step 2** so non-technical users feel guided like talking to an experienced product partner—never interrogated by a 20-question survey.

---

## 1. Dialogue Pacing & Elicitation Modes
- **2–4 Questions Max Per Turn**: Group questions around one theme per turn (0. Necessity & Cost Reality → 1. User & Pain Point → 2. Core Loop & Differentiation → 3. MVP Cut & Tech Form Factor).
- **Two Elicitation Modes**:
  - *Mode A (AI Guided Q&A + Spot Checks)*: Propose 2–3 concrete defaults when the user is unsure, and spot-check realistic edge cases (*"如果客户只退一半款/只还一部分钱，系统怎么记？"*).
  - *Mode B (Mind-Map to Markdown)*: Encourage the user to sketch a rough cross-end mind map (entry → action → state return), then convert it into structured Markdown and highlight dead ends or missing entries.
- **Two-Layer Product Expression**: Capture both **Layer 1: Operational Flow** (step-by-step actions & data transitions) and **Layer 2: Real Retention Hook** (e.g., in a repair app, post-submission progress visibility matters more than form fields).
- **True Small Project & MVP vs. Prototype**: Measure scope by complexity (*1 primary user role + 1 concrete problem + 1 core loop*), never by page count (3 pages with multi-role RBAC + payments is a large project!). Remind users that an MVP is **a minimum-cost experiment to validate one core hypothesis**—not a "50%-feature lite clone" and not a mere clickable demo prototype.

---

## 2. Seven Blind Spots Beginners Almost Always Miss (Check Proactively)

1. **Roles & Visibility Boundaries**:
   - Is there only one user role, or Visitor vs. Logged-in User vs. Admin? Can users see each other's records, or only their own?
2. **Form-Factor Right-Sizing (Avoid Overbuilding)**:
   - *Personal batch tool / report generator* → Python/Node CLI or local script (no web app needed).
   - *Single-user calculator / formatter / canvas tool* → Pure frontend web app with local storage / file export (no backend/DB needed in v1).
   - *Multi-user accounts, shared data, payments, AI API keys, or cross-device sync* → Full-stack web / mini-program (`frontend-skeleton` → `database-design` → `backend-skeleton`).
   - *Mobile need without native hardware APIs* → Responsive Web MVP or WeChat Mini-Program first before expensive iOS/Android native apps.
3. **External Qualifications, Domain & ICP Filing Chain (个人开发者卡脖子资质与域名备案链)**:
   - **Domain + HTTPS + ICP Chain**: Even if building **only an App or WeChat Mini-Program with zero web pages**, talking to a self-hosted cloud server requires a **domain + HTTPS + ICP备案** when the server is in Mainland China (`目标用户在哪 → 服务器放大陆还是境外 → 是否需要实名与ICP备案`). Warn against low-trust disposable TLDs (`.xyz`/`.top`) and first-year discount renewal traps.
   - **Enterprise License Blockers**: Warn early on **WeChat/Alipay official merchant payment**, **SMS signature approval**, **restricted Mini-Program categories** (UGC/AI generation/finance/medical), or **enterprise OAuth**. Always propose a **zero-blocker v1 fallback** (email OTP, redeem codes/overseas checkout where applicable, Web H5 MVP first).
4. **Cold-Start & Empty Content Problem**:
   - For community/marketplace/template apps: what does User #1 see when the database has zero posts/templates? (Plan seed content or single-player utility value first!)
5. **AI / Third-Party Cost & Failure Reality**:
   - If the product calls LLMs, image generators, OCR, or SMS APIs: who pays for quota, what is the usage limit per user in v1, and what happens when the external API times out?
6. **Anti-Scope-Creep MVP Razor**:
   - Actively push common v2 traps **out of v1** unless essential to the core value: full multi-provider OAuth matrix, multi-currency billing, complex RBAC role builders, real-time chat, custom theme editors, notification centers.
7. **Verifiable "v1 Done" Definition**:
   - Replace vague goals (*"做出一个好用的简历助手"*) with concrete end-to-end checks (*"当已登录用户上传 ≤10MB PDF 简历并输入目标岗位时，系统应在 30 秒内生成修改建议并支持导出 Markdown，且刷新页面历史记录不丢失"*).

---

## 3. Epistemic Truth Tags, Compaction Survival & 8-Dimension Stop-Asking Rule

Prevent multi-turn interview drift, context-compression amnesia, and AI self-confirmation:

1. **4 Epistemic Requirement States**:
   - `fact`: Verified directly from existing repo code, schema, or official third-party docs.
   - `candidate`: Proposed by AI or tentatively brainstormed—**never treat `candidate` as `confirmed` until the user approves it**.
   - `confirmed`: Explicitly decided by the user (or approved `explicit-default`).
   - `deferred`: Postponed beyond v1—must carry a concrete **`resume_condition`** (e.g., *"日订单 > 50 单后再接企业微信自动通知"*), never arbitrary calendar guesses.
2. **Conflict Preservation (防静默覆盖)**: When a new user statement contradicts an earlier `confirmed` decision, surface both side-by-side and ask whether the new statement is a **narrow exception** or a **full rule replacement**.
3. **8-Dimension Readiness Stop-Asking Gate**: Check **(1) Core Goal, (2) Actors/Roles, (3) v1 Scope/Non-Goals, (4) Key Business/Permission Rules, (5) Core Data Objects, (6) Failure/Timeout Recovery, (7) Compliance/Cost Constraints, (8) Acceptance Criteria**. Once zero high-impact blockers remain across these 8 dimensions, **stop asking questions**—record low-risk details as `explicit-default` (flagged clearly for user review) and generate the Charter.
4. **Compact `question_state` Tracker (Long-Interview Anti-Amnesia)**: During multi-turn discovery, keep a brief running ledger (`Confirmed` / `Open Blockers` / `Explicit Defaults`) so context compaction never causes repeat questions.
