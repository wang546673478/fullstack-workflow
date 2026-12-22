---
name: project-kickoff
description: Guides pre-code product discovery, idea refinement, competitor/open-source checks, MVP scope slicing, and writes a Single-Source-of-Truth Project Charter (立项文档) before any code is written. Use when the user has a new app/product idea, says "我想做个项目", "帮我立项", "梳理需求", or starts an empty project workspace before frontend, backend, or database scaffolding.
---

# Project Kickoff & Charter (立项先行法：先聊透产品，再写第一行代码)

**Hard Stop on Premature Coding**: When a user says *"帮我做一个某某项目"*, **do NOT create source files, install dependencies, or scaffold code yet**. Act as **Product Co-Founder + Systems Architect** first. Rebuilding a wrong product foundation leaves dead code, compatibility patches, and architectural drift—lock the Project Charter first.

*Full-Stack Pipeline Position*: **Stage 0** of `fullstack-workflow` (feeds directly into `frontend-skeleton`, `database-design`, and `backend-skeleton`).

## Workflow

### Step 1: Workspace Hygiene & Zero-Code Mode Declaration
1. **Check Workspace Folder**: Recommend a dedicated empty folder named in lowercase English `kebab-case` or `snake_case` (e.g., `task-manager`, `resume-assistant`). Warn gently if the current directory uses Chinese/spaces/special characters or throwaway names (`新建文件夹`, `测试项目`, `demo1`), as those break package managers, Docker, and deployment scripts later.
2. **Set Expectations**: Tell the user explicitly: *"当前处于立项与产品设计阶段，我们先不写业务代码，把产品定位、MVP 边界和主流程定清楚落成文档后再动手。"*

### Step 2: Structured Product Co-Founder Dialogue (查漏补缺 + 防失忆收敛)
Interview collaboratively (**2–4 focused questions per turn**, offering concrete options when the user is unsure—see [references/discovery-playbook.md](references/discovery-playbook.md)):
1. **Epistemic Hygiene & Stop-Asking Rule**: Never confuse an AI suggestion (`candidate`) with user approval (`confirmed`). Stop interviewing as soon as the **8 Readiness Dimensions** have zero high-impact blockers—assign `explicit-default` to minor choices instead of dragging out Q&A, preserve contradictions explicitly if a new answer clashes with an earlier rule, and tag `deferred` items with a concrete `resume_condition` (never fake calendar dates).
2. **Devil's Advocate Feasibility & Cost Gate ("要不要做"反面论证)**: Before designing features, challenge *why target users would switch from current habits/competitors* (not just *"can AI code it?"*), audit ongoing post-launch unit economics (per-call LLM/API/storage fees, solo maintenance load), and distinguish a **Clickable Prototype** from a **Hypothesis-Testing MVP** (*True Small Project = 1 primary user role + 1 concrete problem + 1 core end-to-end loop*).
3. **Clarify Core Identity & Two-Layer Flow**: Target user persona, exact pain point, **Layer 1 Operational Flow** (entry → action → data handoff) + **Layer 2 Retention Hook** (the real anxiety/value moment), supporting user mind-map → Markdown conversion when flows span multiple ends.
4. **Walk Blind Spots & Compliance Chain**: Proactively surface roles/permissions, moderation, abnormal states, data ownership, and **external qualification/domain blockers** (even pure Apps/Mini-Programs calling a Mainland China server require a registered domain + HTTPS + ICP filing; enterprise payment/SMS/category gates).
5. **Competitor & Open-Source Scan**: When web search is available, scan existing products/open-source repos to reality-check uniqueness, borrow proven UX flows, and sharpen the **Differentiator (项目爆点/差异点)**.
6. **Right-Size Form Factor & MVP Razor**:
   - Decide whether v1 truly needs a full Web/Mini-Program/App stack—or just a local automation script / pure frontend tool.
   - Slice ruthlessly into **v1 Must-Have (核心闭环)**, **v2 Deferred (留边界+重启触发条件，暂不开发)**, and **Explicitly Out (当前坚决不做)**.

### Step 3: Materialize Acyclic Charter & 6-Element Feature Docs (`docs/`)
Once choices converge, write a **strictly one-way acyclic document set** using [references/templates.md](references/templates.md) (**pragmatism over perfection**; keep sensitive commercial/budget notes in `.gitignore`-excluded `dev-docs/`):
- **Core Charter (`docs/project-charter.md`) & North Star (`docs/vision.md`)**: All 8 mandatory charter sections (Overview, MVP Boundaries & Non-Goals, User Journeys, Core Business Objects, Initial Form Factor, Differentiator, v1→v2 Macro-Stages where every stage closes a real user business loop, Verifiable v1 Acceptance Rules). For long-lived products, distill the 5–8 **immutable product redlines** into a ≤40-line `docs/vision.md` (North Star) so future AI turns self-filter off-track design choices without interrupting the owner.
- **6-Element Feature List (`docs/feature-list.md`)**: For multi-feature projects, specify *Who uses it, Inputs, Outputs/State, Roles/Permissions, Happy Path, Edge/Error Cases* per feature. Extract complex state machines (RBAC, orders, payments, or uncertain modules) into standalone docs linked one-way from `feature-list.md` (ban circular doc references and ban premature code-level plans before stack lock).

### Step 4: Initialize Baseline & Hand Off to Next Stage
- Confirm the charter with the user, initialize Git (`.gitignore` + initial commit `docs: add project charter`) if not initialized, and write a brief root `AGENTS.md` pointer anchoring future work to `docs/project-charter.md`.
- Hand off cleanly based on form factor:
  - **Standalone script / CLI** → implement directly without web scaffolding.
  - **Multi-page Web / SaaS / Admin / Mini-Program** → proceed to `fullstack-workflow` (starting with `frontend-skeleton`).
