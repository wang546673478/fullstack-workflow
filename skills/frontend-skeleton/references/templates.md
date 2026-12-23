# Frontend Skeleton Templates

Use these templates in **Step 5** before writing Phase-1 application code.

---

## 1. Frontend Skeleton Implementation Plan (`docs/frontend-skeleton-plan.md`)

```markdown
# Frontend Skeleton Implementation Plan

## 1. Visual Style & Viewport Contract
- **Style Direction**: [e.g., Modern Minimal SaaS / High-Density Enterprise Admin]
- **References**: [URLs or screenshots analyzed for rhythm, density, and hierarchy]
- **Viewport Priority**: [Desktop-first 1440px / Mobile-first 390px / Responsive]
- **Information Density**: [Compact / Balanced / Spacious]

## 2. Frontend Tech Stack (Project & Routing)
- **Framework & Build**: [e.g., React 19 + TypeScript + Vite / Next.js App Router / Vue 3 + Vite]
- **Routing**: [e.g., React Router v7 / File-based routing / Vue Router]
- **State & Server Data**: [e.g., Zustand + TanStack Query / Pinia]

## 3. UI Component Library & Icons (Control Consistency)
- **UI Component Library**: [e.g., shadcn/ui / Ant Design v5 / Naive UI]
- **Icon Library**: [Single set only, e.g., lucide-react, default 16px/18px]

## 4. Directory Structure
- `src/app/` or `src/pages/` — Route entry shells only (thin pages)
- `src/layouts/` — Shared shells (`AppShell`, `AuthLayout`)
- `src/components/ui/` — UI library primitives & project-wide base wrappers
- `src/components/common/` — Shared state views (`EmptyState`, `ErrorState`, `PageHeader`)
- `src/features/<module>/` — Domain-isolated components, hooks, types, and API adapters
- `src/services/` — Unified HTTP client (`401` lock, error toast), DTO mappers, and optional typed mocks
- `src/config/` — Validated environment config (`env.ts`) + `.env.example`
- `src/styles/` — Global reset, Design Tokens (`tokens.css` incl. z-index layers), and theme definitions
- `src/locales/` — Centralized copy dictionaries (`zh-CN`, `en-US`)

## 5. Business Module & API Contract Boundaries
- Planned isolated modules: [e.g., `auth`, `dashboard`, `users`, `billing`, `settings`]
- Cross-module rule: Features must not import internal files from sibling features; lift shared pieces to `src/components/` or `src/services/`.
- API Contract & Mock rule: Backend responses (`snake_case`, `*_cents`, UTC strings, nullable lists) normalize inside `api.ts` adapters before reaching UI components; `VITE_USE_MOCK` toggles typed mocks cleanly when backend is unfinished.

## 6. Foundation Components & Guards to Encapsulate First
- Layout & routing guards: `AppShell`, `AuthLayout`, `ProtectedRoute`, `ErrorBoundary`, `NotFoundPage (404)`, `ForbiddenPage (403)`
- Feedback & states: `LoadingSkeleton`, `EmptyState`, `ErrorState`, `ConfirmDialog`
- High-frequency wrappers (if needed): `[e.g., DataTableShell, PageHeader, FormSection]`

## 7. Design Tokens
- All colors, typography, spacing, radii, borders, and shadows derive from `src/styles/tokens.css` (mapped into Tailwind/UI-library theme config).

## 8. Theme & Multi-Language (i18n) Reservation
- **Theme**: Semantic roles (`--bg`, `--surface`, `--text`, `--primary`, `--border`) wired to UI library `ThemeProvider`/`ConfigProvider`; dark-mode hook reserved via `[data-theme]`.
- **i18n**: Copy accessed through `t('key')` (or centralized dictionary module); buttons/headers tested against 1.8x English text length expansion.

## 9. Phase 1 Scope (Runnable Skeleton ONLY)
- Project initialization, linter/TypeScript config, directory skeleton, UI library + token wiring, `AppShell` + `AuthLayout`, unified HTTP client, and 1–2 placeholder routes demonstrating layout, tokens, and standard components.
- **Out of Scope for Phase 1**: Real business forms, CRUD logic, and secondary feature pages.

## 10. Phase 1 Acceptance Criteria
- [ ] Dev server boots cleanly and production build (`npm run build`) passes with zero errors.
- [ ] Navigating between `AppShell` route and `AuthLayout` route works smoothly.
- [ ] Changing `--color-primary` in one token file updates buttons/highlights globally.
- [ ] No hardcoded hex colors, arbitrary pixel font sizes, or duplicate raw HTML controls exist.
- [ ] Clean initial Git commit (`chore: bootstrap frontend skeleton`) created before Phase 2.
```

---

## 2. Project Agent Constitution Snippet (`AGENTS.md` / `GEMINI.md`)

Append or merge these rules into the project root `AGENTS.md` (or `GEMINI.md`; adjust `frontend/src/` prefix to `src/` in single-package frontend repos so `lychee --offline` verifies every link) so every future AI session respects the skeleton boundaries:

```markdown
## Frontend Architecture & UI Guardrails ([docs/frontend-skeleton-plan.md](docs/frontend-skeleton-plan.md))

1. **Framework & UI Library First**: Strictly follow the official conventions of [Framework]. Always reuse components from [UI Component Library] before writing custom controls. Do not hand-roll raw buttons, modals, inputs, selects, tables, or toasts when the UI library provides them.
2. **Rule of >2 (No Copy-Paste UI)**: Whenever a similar UI structure appears more than twice across the project, extract it into a reusable component ([frontend/src/components/](frontend/src/components/) for cross-domain UI, `features/<module>/components/` for module-scoped UI). Duplicate copy-pasted markup is forbidden.
3. **Design Tokens Only (No Magic Styles)**: Pull all colors, font sizes, line heights, spacing, border radii, borders, and shadows from unified Design Tokens ([tokens.css](frontend/src/styles/tokens.css)). Do not scatter hardcoded hex values or arbitrary pixel values (`15px`, `13px`, `#3b82f6`) in page files.
4. **Layout, Routing & API Contract Boundaries**:
   - Pages must mount inside [frontend/src/layouts/](frontend/src/layouts/) shells (`AppShell`, `AuthLayout`) with `ProtectedRoute` and `ErrorBoundary`; never re-implement global navigation or sidebars inside individual pages.
   - Keep domain logic inside [frontend/src/features/](frontend/src/features/) (`<module>/`) with zero business barrel files; do not reach into another feature's internal files.
   - Route all network calls through [frontend/src/services/](frontend/src/services/) (env-configured `baseURL`, never hardcoded `localhost`) and normalize backend DTOs (`snake_case`, `*_cents`, nullable fields) in service adapters so backend field changes never break page templates directly.
5. **Theme, Icons, Z-Index & i18n Hygiene**:
   - Use only semantic theme tokens for colors and z-index layers (`--z-modal`, `--z-toast`, never arbitrary `99999`).
   - Use only `[Icon Library]` icons at consistent sizes; never use Emojis as UI icons.
   - Keep user-facing text in centralized locale/copy files ([frontend/src/locales/](frontend/src/locales/)) and guard flex/grid containers (`min-w-0`, wrapping/truncation) against multi-language text expansion.
6. **Complete Page States & Safe Mutations**:
   - Every data-driven view must handle `Loading`, `Empty`, `Error`, and `Ready` states using [frontend/src/components/common/](frontend/src/components/common/).
   - Every form submission/mutation button must lock (`loading`/`disabled`) while in flight to prevent double-submit, and destructive actions must confirm via `ConfirmDialog`.
```

---

## 3. Starter Semantic Design Tokens (`src/styles/tokens.css`)

Adapt exact values to the chosen Visual Style Direction, then map your Tailwind config and UI library `ConfigProvider` / theme to these variables:

```css
:root {
  /* Semantic Brand & Feedback */
  --color-primary: #2563eb;
  --color-primary-hover: #1d4ed8;
  --color-success: #16a34a;
  --color-warning: #d97706;
  --color-danger: #dc2626;

  /* Neutral Surfaces & Text */
  --color-bg: #f8fafc;
  --color-surface: #ffffff;
  --color-surface-muted: #f1f5f9;
  --color-border: #e2e8f0;
  --color-text-primary: #0f172a;
  --color-text-secondary: #475569;
  --color-text-muted: #94a3b8;

  /* Typography Scale */
  --font-sans: "Inter", "PingFang SC", "Microsoft YaHei", system-ui, sans-serif;
  --text-xs: 0.75rem;    /* 12px */
  --text-sm: 0.875rem;   /* 14px */
  --text-base: 1rem;     /* 16px */
  --text-lg: 1.125rem;   /* 18px */
  --text-xl: 1.25rem;    /* 20px */
  --text-2xl: 1.5rem;    /* 24px */
  --leading-normal: 1.5;
  --leading-tight: 1.25;

  /* 4px-Base Spacing & Shape Scale */
  --space-1: 0.25rem;    /* 4px */
  --space-2: 0.5rem;     /* 8px */
  --space-3: 0.75rem;    /* 12px */
  --space-4: 1rem;       /* 16px */
  --space-6: 1.5rem;     /* 24px */
  --space-8: 2rem;       /* 32px */
  --radius-sm: 0.375rem; /* 6px */
  --radius-md: 0.5rem;   /* 8px */
  --radius-lg: 0.75rem;  /* 12px */
  --shadow-sm: 0 1px 2px rgba(15, 23, 42, 0.05);
  --shadow-md: 0 4px 12px rgba(15, 23, 42, 0.08);

  /* Z-Index Layer Scale (Prevents Modal/Toast Overlap Wars) */
  --z-sticky: 100;
  --z-dropdown: 200;
  --z-drawer: 300;
  --z-modal: 400;
  --z-popover: 500;
  --z-toast: 600;
}

[data-theme="dark"] {
  --color-bg: #0b0f19;
  --color-surface: #111827;
  --color-surface-muted: #1f2937;
  --color-border: #273244;
  --color-text-primary: #f8fafc;
  --color-text-secondary: #cbd5e1;
  --color-text-muted: #64748b;
}
```

---

## 4. Existing Project Retrofit Audit & Migration Plan (`docs/frontend-skeleton-retrofit.md`)

Use this template when adding a skeleton to an **existing** frontend project:

```markdown
# Frontend Skeleton Retrofit Plan (存量项目补骨架方案)

## 1. Current State Audit (现状体检)
- **Existing Framework & Router**: [What is already installed]
- **UI Libraries / Icons Found**: [List mixed libraries or raw hand-rolled controls; pick ONE winner to keep]
- **Style Drift**: [Hardcoded hex count, inconsistent font sizes/radii, global CSS collisions]
- **Repeated UI Candidates (>2 occurrences)**: [e.g., 4 hand-written modals, 3 sidebars, 5 table headers]
- **API Sprawl & Contract Drift (前后端接口错位点)**: [Direct `fetch`/`axios` inside pages, hardcoded `localhost` URLs, mismatched field names `snake_case` vs `camelCase`, unguarded null accesses causing white-screens, missing `Loading`/`Error` states, duplicate `401` toasts]
- **Auth, Guard & Form Gaps**: [Missing `ProtectedRoute`, no `404`/`ErrorBoundary`, forms lacking double-submit locks]

## 2. Target Standard (收敛标准)
- **Kept Stack & Single UI Library**: [...]
- **Canonical Visual Baseline**: [Pick the best-looking existing page OR user reference as the baseline]
- **Token & Z-Index Mapping**: [Map top scattered colors/sizes/z-indexes into `src/styles/tokens.css`]
- **API Adapter Boundary**: [Define typed DTO mappers in `src/services/` or `src/features/<module>/api.ts` so UI consumes clean view models]

## 3. Incremental Rollout Phases (严禁一次性全量重写)
- **Phase R1 (Freeze & Foundation — Zero Business Logic Change)**:
  - Write `AGENTS.md` guardrails.
  - Add `tokens.css`, `AppShell`/`AuthLayout`, `services/http`, and shared `Loading`/`Empty`/`Error` components.
  - Build passes → Git Commit (`chore: add frontend skeleton foundation`).
- **Phase R2 (Pilot Migration — 1 Low-Risk Module)**:
  - Migrate ONE small module (e.g., `login` or `settings`) onto the new layout shell, UI library, and tokens.
  - Verify visually & functionally → Git Commit.
- **Phase R3 (Module-by-Module Convergence)**:
  - Ordered module queue: `[Module A] → [Module B] → [Module C]` (one PR/commit per module).
  - Remove deprecated duplicate components/styles only after their last consumer migrates.
```
