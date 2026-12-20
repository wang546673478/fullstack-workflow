# Frontend Stack Selection & Engineering Supplements

Use this reference when the user asks for stack advice or is unfamiliar with frontend engineering. Always explain recommendations in plain language: **Framework = project & routing skeleton**, **UI Library = unified controls**.

## 1. Visual Style Archetypes

| Archetype | Best For | Visual & Layout Characteristics |
| :--- | :--- | :--- |
| **Enterprise Admin (企业级管理台)** | ERP, CRM, internal back-office, data ops | High information density, compact spacing, left sidebar + top header, heavy tables/filters/forms, efficiency over decoration. |
| **Modern Minimal SaaS (现代极简 SaaS)** | Productivity tools, B2B SaaS, workspace apps | Neutral surfaces, crisp hairline borders (`1px`), restrained single accent color, generous breathing room, clear card hierarchy. |
| **Tech / AI Product (科技感 / AI 工具)** | AI chat/copilots, dev tools, creative studios | Optional dark/dual theme, subtle surface elevation, streaming/status indicators, focused workspace canvas with quiet chrome. |
| **Apple Liquid Glass (玻璃拟态 / 液态玻璃)** | Consumer showcase, media, macOS/iOS-inspired web apps | Translucent blurred surfaces (`backdrop-filter`), layered depth, soft specular borders, restrained content clutter. |
| **Material / Structured System** | Cross-platform utility apps, multi-role portals | Explicit elevation hierarchy, standardized motion, strict component states and accessibility contrast. |
| **Content Feed / Community (信息流与内容型)** | Knowledge bases, forums, media, e-commerce feeds | Reading comfort first, strong typographic hierarchy, constrained line length, scannable cards/lists. |

## 2. Recommended Default Combos by Project Type

When the user says *"我不懂前端，你帮我定"*, pick the safest mature stack with high AI code-generation reliability:

| Project Type | Frontend Framework | UI Component Library | Styling & Tokens | Why This Works Best with AI |
| :--- | :--- | :--- | :--- | :--- |
| **Modern SaaS / AI Web App** | React + Vite *(or Next.js App Router if SSR/SEO needed)* | **shadcn/ui** (Radix + Tailwind) *or* **Mantine** | Tailwind CSS + CSS Variables | Huge ecosystem; `shadcn/ui` lives in `components/ui/` with semantic CSS variables baked in; easy to customize without fighting overrides. |
| **Enterprise Admin / Back-Office (React)** | React + Vite | **Ant Design (antd v5)** | AntD Design Token (`ConfigProvider`) + CSS Modules/Tailwind | Out-of-the-box tables, complex forms, modals, date pickers, trees, and permissions layout (`ProComponents`). Minimal custom wheel-reinvention. |
| **Enterprise Admin / Business Web (Vue)** | Vue 3 + Vite + Pinia + Vue Router | **Element Plus** *or* **Naive UI** | CSS Variables + Library Theme Overrides (+ UnoCSS/Tailwind) | Strict single-file component (`.vue`) structure; mature form/table ecosystems; very predictable for AI generation. |
| **Marketing / Company Website** | Next.js *or* Astro | Minimal headless primitives + custom Token components | Tailwind CSS + CSS Variables | Fast static/SSR output, strong SEO, full typographic and layout freedom without heavy admin widget bloat. |
| **Mobile H5 Web App** | Vue 3 + Vite *(or React + Vite)* | **Vant** (Vue) *or* **Ant Design Mobile** (React) | CSS Variables + `px`/viewport tokens | Touch-ready mobile controls, bottom sheets, safe-area handling, and mobile toast/dialog conventions built in. |
| **WeChat / Cross-Platform Mini-Program** | **uni-app** (Vue 3) *or* **Taro** (React/Vue) | **wot-design-uni** / **NutUI** | Global SCSS/CSS Variables | Mature multi-end build pipeline with ready-made mini-program form, navigation, and modal primitives. |

## 3. Nine Hidden Pieces Non-Frontend Users Need (Always Supplement)

Recordings and briefs from non-frontend users rarely mention plumbing, yet skipping these causes immediate chaos once page count grows:

1. **Unified Layout Shells (`layouts/`)**:
   - Build `AppShell` (sidebar, header, breadcrumbs, content container, user menu) and `AuthLayout` (login/register/reset centered frame) **once** in Phase 1.
   - Child pages render *only* their inner content inside the router outlet—never let AI re-create navigation bars inside page files.
2. **Route Guards, Fallback Pages & Error Boundary**:
   - Include a `ProtectedRoute` wrapper (checks auth/role before rendering private pages), dedicated `403` (no permission) and `404` (not found) pages, and a top-level `ErrorBoundary` so a single runtime error shows a recoverable fallback card rather than a blank white screen.
3. **Single Icon Set Rule**:
   - Lock **one** icon package across the entire app (e.g., `lucide-react` or `@ant-design/icons`) with consistent size (`16px`/`20px`) and stroke width.
   - Never mix multiple icon packs or use raw Emojis (`✨`, `🔥`, `📁`) as functional UI icons.
4. **Centralized HTTP Client & Single-401 Lock (`services/http.ts`)**:
   - Wrap `fetch` or `axios` in one place handling env-configured `baseURL`, auth headers/cookies, response unwrapping, and unified error Toasts.
   - Deduplicate `401 Unauthorized` handling so 8 parallel failed requests trigger **one** clean redirect/toast to `/login?redirect=...`, not 8 stacked error popups.
5. **Typed API Contracts, DTO Adapters & Mock Switch (Fixes "前后端接口对不上")**:
   - Define explicit TypeScript types/schemas for every API payload inside `src/features/<module>/api.ts` or `src/services/`.
   - Map backend raw fields (`snake_case`, integer `amount_cents`, UTC timestamps, nullable arrays `?? []`) inside an **adapter function** once at the API boundary—never read deep unvalidated paths (`data.user_info.nick_name`) directly inside JSX/templates.
   - When polishing frontend before backend exists, serve realistic typed mock data behind the exact same service functions (`VITE_USE_MOCK=true`) so switching to real backend requires zero UI component edits.
6. **Form Validation & Double-Submit Lock**:
   - Standardize one form + validation solution (e.g., `react-hook-form` + `zod`, or UI library `<Form>` rules).
   - Every mutation/submit button must bind `loading` / `disabled` while in flight to prevent duplicate orders/submissions, and destructive actions must use a shared `ConfirmDialog`.
7. **Four Standard UI States (`Loading` / `Empty` / `Error` / `Ready`)**:
   - Provide reusable `<PageSkeleton />`, `<EmptyState />`, and `<ErrorState onRetry />` components in the skeleton so AI never leaves pages blank during loading or crashes on empty arrays.
8. **Environment Config & Z-Index Layer Scale**:
   - Validate required `VITE_*` / `NEXT_PUBLIC_*` env vars at startup in `src/config/env.ts` (and commit `.env.example`) instead of scattering raw env reads or hardcoded `localhost` ports.
   - Lock z-index tokens (`sticky`, `drawer`, `modal`, `popover`, `toast`) in `tokens.css` so modals, dropdowns, and toasts never fight with `z-index: 99999`.
9. **Viewport & Responsive Contract**:
   - Explicitly declare whether the app is **Desktop-First** (e.g., `1440px` base, graceful adaptation to `1024px`/`768px`), **Mobile-First** (`390px` base), or **Responsive Dual-End**, and lock container max-widths and grid gaps upfront.
10. **File Upload & AI/SSE Streaming Client Wrappers (When Applicable)**:
    - **Uploads**: Centralize a shared upload helper that checks max file size and allowed MIME extensions *before* sending, displays upload progress, and stores only the returned file key/URL.
    - **SSE / Streaming**: Wrap `fetch` readable streams in `services/stream.ts` with `AbortController` (user "Stop Generating" button), heartbeat/idle timeout detection, and structured `event: error` handling so mid-stream failures cleanly exit loading state instead of freezing the UI.

---

## 4. Anti-"AI Plastic Slop" 6-Symptom Diagnostic & Negative Token Rules (`Ep63`)

Giving AI a `tokens.css` palette without **Negative Usage Prohibitions (`反向禁令`)** still fails (AI legally pulls `--color-primary` and paints whole cards/headers purple-blue). Enforce these 6 anti-slop guardrails:

1. **Ban Unprompted Purple-Blue Gradients & Glow Blobs**: Unless explicitly requested by brand guidelines, forbid purple/cyan gradients, neon borders, and floating blurred background blobs. Keep 85–90% of app surfaces neutral; **at most ONE solid primary-color CTA button per screen focus area**.
2. **Typography Hierarchy & Max Reading Width**: Differentiate hierarchy via font weight, tracking, and 3 clear ink contrast tiers (`primary`, `secondary`, `muted`)—not font-size alone. Constrain long-form prose containers to `60–75ch` (`35–42` Chinese characters per line) so wide monitors never stretch 80-char eye-losing lines.
3. **Ban Nested Card-in-Card Boxes (`拒绝大卡套中卡套小框`)**: Prefer whitespace, background lightness steps, or subtle hairline dividers (`1px`) over wrapping every group in bordered shadow cards.
4. **Ban Cliché Flyer Heroes & Triple-Redundant Form/DB Jargon**:
   - Avoid the generic *"ALL-CAPS tracked badge + centered slogan + 2 buttons with `→` + 3 identical icon-circle cards"* SaaS template.
   - Never repeat the same phrase three times (*Label: "商品名称" + Placeholder: "请输入商品名称" + Helper: "请在此输入您的商品名称"*). Translate validation errors into plain human guidance—never expose raw DB/schema jargon (*"字符串长度需在6到20字符之间用于唯一标识校验"*).
5. **Gestalt Proximity Spacing (`内紧外松`)**: Spacing *inside* a component/card must always be smaller than spacing *between* sibling cards/sections so visual grouping reads instantly.
6. **The Cover-the-Logo Brand Test & Real-Browser Dual-Viewport Check**:
   - Cover the top-left logo and product name: if the page looks interchangeable with any generic cloud/chat/admin template, anchor the **First-Screen Flagship Benchmark (`第一屏标杆`)** around the product's actual domain workflow before generating secondary pages.
   - Always verify rendered pages in a real browser at both desktop (`1440px`) and mobile (`390px`) widths to catch 4-character button text wrapping, low-contrast gray text, and 2–3px icon alignment bugs.
