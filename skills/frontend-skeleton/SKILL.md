---
name: frontend-skeleton
description: Architects and bootstraps a unified frontend skeleton before writing business pages—covering visual style, framework vs. UI component library selection, directory and module boundaries, component reuse rules, Design Tokens, i18n/theming readiness, project Agent rules, and a runnable Phase-1 shell. Use when starting a multi-page web app, dashboard, SaaS, admin panel, or mini-program, when the user mentions "前端骨架", "搭前端", "新建前端", or "前端越写越乱/页面风格不统一", or before generating multiple frontend pages from scratch.
---

# Frontend Skeleton (前端骨架先行法)

For any frontend project beyond 1–2 simple static pages, **never generate business pages all at once**. Establish a runnable, rule-bound **Frontend Skeleton** first so every subsequent page grows on the same visual language, component library, directory boundaries, API contracts, and Design Tokens.

*Full-Stack Pipeline (`fullstack-workflow`)*: If product positioning or v1 MVP scope is still vague, run `project-kickoff` (`docs/project-charter.md`) first; after main frontend flows are shaped on typed mocks, hand off to `database-design` → `backend-skeleton`.

## Workflow

### Step 1: Lock Runtime Scenario, Visual Style & First-Screen Benchmark
- Confirm the **Frontend Runtime Scenario** first (`Web` / `Native or Cross-Platform App` / `Mini-Program` / `Hardware GUI`) so AI never defaults to web React patterns on non-web targets.
- Determine the unified product tone and information density (Enterprise Admin, clean SaaS, Glassmorphism, Material, Dark AI/Tech, or Content Feed); ban vague adjectives (*"高级/简洁/现代"* trigger statistical-average AI templates).
- If the user has no style in mind, ask for **1–3 liked reference URLs or screenshots** to analyze rhythm, whitespace, and density (learn structure, never clone).
- **First-Screen Flagship Benchmark (`第一屏标杆`) & Visual Craft Synergy**: Lock one core flagship screen first so it passes the **Brand Test** (cover the logo/name—it must not look like 100 generic AI template sites), extract tokens from it, and pair with visual craft skills (`impeccable`, `design-taste-frontend`, `unslop`, `glisse`) while feeding all palette/spacing refinements back into `tokens.css`.

### Step 2: Separate Framework from UI Component Library
Keep project engineering and control styling distinct—**the framework governs project structure; the UI library governs control consistency**:
- Prefer **mature frameworks + mature UI component libraries** so AI works inside established conventions rather than inventing ad-hoc structures from scratch.
- If the user is non-technical, recommend a battle-tested default combo by project type using [references/stack-selection.md](references/stack-selection.md) (also covers layout shells, API client layer, single icon set, and loading/empty/error states).

### Step 3: Define Architecture, Contracts & Reuse Boundaries
1. **Directory Boundaries**: Assign strict locations for `pages/routes`, `layouts`, `components/ui` (shared), `features/<module>` (domain code), `services/` (HTTP + typed DTO adapters + optional mocks), `config/env`, `styles/tokens`, and `locales`.
2. **Module Isolation**: Isolate business domains (`auth`, `user`, `orders`, `content`, `settings`) so future edits stay local.
3. **Layout Shells, Route Guards & Error Boundaries**: Centralize `AppShell` vs. `AuthLayout`, `ProtectedRoute` auth/role guards, `403`/`404` fallback pages, and a top-level `ErrorBoundary` so one broken widget never white-screens the app.
4. **API Contract & Adapter Layer (Prevent Frontend-Backend Drift)**:
   - Centralize `services/http` (env-validated `baseURL`, auth injection, single-toast `401` redirect lock).
   - Normalize backend DTOs (`snake_case` ↔ `camelCase`, `amount_cents` formatting, nullable defaults) in `services/` adapters—never scatter raw backend field paths across page templates. Support a typed mock switch when backend APIs are not ready yet.
   - Standardize **File Upload** (size/MIME pre-check, upload progress, abort/error recovery) and **AI/SSE Streaming** (`AbortController` cancel button, partial-chunk render, mid-stream error/timeout fallback so UI never hangs on *"生成中..."*) inside `services/` helpers when needed.
5. **Component Reuse, Forms & Rule of >2**:
   - Priority order: **UI Library Component → Thin Project Wrapper → Custom Business Component**.
   - Standardize one form + validation pattern with mandatory **action behavior contracts** (submit-loading locks against double-clicks, retry vs. non-retryable failure feedback, `AbortController` cancellation on navigation/unmount, and confirm dialogs for destructive actions).
   - **Rule of >2 & Leaf vs. Dead-Code Clarity**: Any UI pattern appearing **more than twice** must be abstracted into a reusable component. Distinguish **intentional leaf components / mock stubs** (`USE_MOCK` flagged explicitly) from unreachable dead code so mock data never masquerades as live persistence.

### Step 4: Prepare Style Tokens, Negative Prohibitions, Theme & i18n
- **Design Tokens + Negative Usage Prohibitions (`反向禁令`)**: Defining `tokens.css` colors/sizes/z-indexes is **not enough**—enforce *when NOT to use them* ([references/stack-selection.md](references/stack-selection.md)): max 1 solid primary CTA per viewport region (never flood surfaces with brand color), separate groups via whitespace/lightness before nesting card-in-card boxes, constrain prose line width (`60–75ch` / `35–42` Chinese chars), ensure inner card padding < outer gap between cards, and write human validation copy (no triple-redundant label/placeholder/helper or raw DB schema jargon).
- **Theme Readiness**: Reference semantic color roles (`primary`, `bg`, `surface`, `text`, `border`, `danger`) rather than hardcoded palette values so re-theming or dark mode stays centralized.
- **i18n & Text-Expansion Readiness**: If multi-language (e.g., zh/en) is needed or plausible, centralize UI copy in locale dictionaries and build resilient layouts (`min-w-0`, flexible button widths) so longer English strings do not overflow controls.

### Step 5: Write Implementation Plan & Project Constitution
Before writing application code, materialize the decisions into two project files using [references/templates.md](references/templates.md):
1. **Implementation Plan** (`docs/frontend-skeleton-plan.md`): Document all 10 required specification items, Phase-1 scope, and acceptance criteria. Pause for user confirmation on major stack/style choices.
2. **Agent Constitution** (`AGENTS.md` or `GEMINI.md`): Persist hard frontend boundary rules into the repo root so all future coding turns enforce framework conventions, UI library reuse, Rule of >2, and Design Token usage.

### Step 6: Bootstrap Runnable Skeleton Only & Git Checkpoint
Execute **Phase 1 (Skeleton Only)**—do **not** build full business pages yet:
- [ ] Initialize framework, router, fail-fast `config/env` validation (`.env.example`), and directory skeleton.
- [ ] Wire UI component library, single icon library, Design Tokens (including z-index scale), theme provider, and optional i18n stub.
- [ ] Build shared layout shells (`AppShell`, `AuthLayout`), `ProtectedRoute` + `403`/`404` + `ErrorBoundary`, unified `services/http` client (with optional typed mock toggle), and standard `Loading` / `Empty` / `Error` state components.
- [ ] Render one minimal flagship shell route and **visually inspect it in a real browser across desktop + narrow mobile viewports** (checking button wrapping, contrast, icon-text alignment, and the Brand Test).
- [ ] Verify dev/build commands + **automated OSS frontend hard guardrails** (hard-block control-flow nesting `> 4` via `oxlint` and cognitive complexity `> 20` on `.ts` / `> 30` on `.tsx` JSX views via `biome`—keeping cohesive flat single-page forms `≤ 800L` warning-free with `> 1200L` god-file cap; enforce `.dependency-cruiser.cjs` feature isolation & 0 runtime circular dependencies, `.ls-lint.yml` regex top-level folder whitelist, Biome `noReExportAll`/`noExplicitAny` = `error` + `noBarrelFile` exempting only `components/{ui,common}` & `layouts` `index.ts`, `knip` 0 dead files/exports, `@ts-ignore`/`biome-ignore`/`oxlint-disable` = `0`, and single HTTP transport) pass with `0` errors (`scan_repo_context.py --verify-ready` exits `0`), create a **Git commit checkpoint** (`chore: bootstrap frontend skeleton`), and only then iterate module by module.

## Retrofitting an Existing Project (存量项目“补骨架/对接口”模式)

When an existing frontend already has business pages without a skeleton—or keeps breaking when backend APIs change—**never rewrite all pages at once**. Follow **Freeze → Extract → Strangler Migration**:

1. **Audit Current Chaos (Read-Only)**: Inventory existing framework/UI packages, scattered colors/font sizes/z-indexes, duplicated layouts/modals/tables, raw inline `fetch` calls, and **frontend-backend field mismatches** (see audit checklist in [references/templates.md](references/templates.md)).
2. **Lock Target Skeleton & Write `AGENTS.md` First**: Decide which incumbent stack/style to keep as the single standard, then write `AGENTS.md` / `GEMINI.md` immediately so **no new mess is added**.
3. **Build the Parallel Skeleton & Adapter Layer**: Add `tokens.css`, shared `AppShell`/`AuthLayout`, `ErrorBoundary`, unified `services/http` + typed DTO adapters, and base UI wrappers **alongside** existing code; verify build passes and commit a Git checkpoint.
4. **Rule for New vs. Old Pages**:
   - **All new pages/features** must strictly mount on the new skeleton, service adapters, and tokens.
   - **Old pages** migrate **one module per Git commit** (extracting raw API fields into `services/` adapters first so backend mismatches stop white-screening UI), verifying behavior after each module.

## Quick Example Triggers

- *"帮我从零做一个 SaaS 后台前端，我对前端不太懂"* → Run Steps 1–6 with recommended defaults from [references/stack-selection.md](references/stack-selection.md).
- *"现在这个项目没有前端骨架，页面越写越乱，帮我补齐前端骨架"* → Run **Retrofitting an Existing Project**: audit first, write `AGENTS.md` + skeleton plan, land the shared skeleton layer in one commit, then schedule module-by-module migration.
