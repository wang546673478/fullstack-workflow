# Project Charter Templates (立项文档模板)

Use Template 1 for standard projects, split into optional companion docs (`docs/product-flows.md`, `docs/roadmap.md`) only when complexity warrants it, and anchor with Template 2 in `AGENTS.md`.

---

## 1. Project Charter SSOT (`docs/project-charter.md`)

```markdown
# Project Charter: [Project Name] (`[english-folder-slug]`)

> Single Source of Truth for product positioning, v1 MVP boundaries, core flows, and acceptance criteria. Update this document before expanding scope.

## 1. 项目立项说明 (Overview & Core Goal)
- **一句话定位**: [面向什么用户，在什么场景下，解决什么具体问题]
- **目标用户**: [核心人群特征与使用痛点]
- **为什么值得做**: [现有替代方案的不足 / 核心价值]
- **v1 第一版唯一核心目标**: [跑通哪一个最小价值闭环]

## 2. 核心功能与边界 (v1 Scope & Hard Non-Goals)
- **v1 必做功能 (Must-Have)**:
  1. [...]
  2. [...]
- **v2+ 延后功能 (Deferred — 仅预留边界，写明重启触发条件 `resume_condition`，v1 不写代码)**:
  - `[功能名]` — *重启触发条件*: `[例如：真实付费用户 > 100 人后再接入多币种账单]`
- **低风险默认约定 (Explicit Defaults — 未逐项追问但公开透明的低风险默认项)**:
  - `[例如：单文件上传上限默认 10MB；分页默认每页 20 条]`
- **当前坚决不做 (Explicit Non-Goals — 严禁 AI 擅自顺手添加)**:
  - [...]

## 3. 产品流程与用户路径 (User Journeys & Data Flow)
- **核心主流程**:
  `[入口/登录] → [步骤 1：输入/选择] → [步骤 2：系统处理/校验] → [步骤 3：结果展示/持久化]`
- **关键页面/视图清单**: [列出 v1 仅需的几个核心页面]
- **异常与边界流转**: [未登录、空数据、处理失败时的用户反馈]

## 4. 数据与业务对象 (Core Business Objects)
*（供后续 `database-design` 与 `backend-skeleton` 直接引用）*
| 业务对象 | 代表含义 | 关键生命周期/状态 | 归属关系 |
| :--- | :--- | :--- | :--- |
| `[e.g., user]` | 注册用户与配额主体 | 正常 / 禁用 | 顶层主体 |
| `[e.g., task]` | 用户发起的一次处理任务 | 待处理 / 处理中 / 成功 / 失败 | 归属 `user` |

## 5. 技术路线初判 (Initial Form Factor & Architecture Shape)
- **产品形态**: [Web MVP / 微信小程序 / 响应式 H5 / 本地桌面或脚本工具]
- **是否需要后端与数据库**: [需要完整前后端+DB / 仅纯前端本地存储 / 仅独立脚本]
- **初步方向**: [前端形态 + 后端职责 + 数据存储方向，具体选型交由对应骨架阶段锁定]

## 6. 项目爆点与差异点 (Differentiator / Hook)
- **同类竞品/开源现状**: [简述市面上已有方案]
- **本项目核心差异/打动点**: [更轻的操作路径 / 针对特定人群的场景适配 / 独特输出体验]

## 7. 后期规划与预留扩展口 (Roadmap & Extension Seams)
- **v1 (MVP)**: [跑通核心单闭环]
- **v2**: [例如接入支付配额 / 团队协作 / 历史统计]
- **长远方向与当前需预留的边界**: [例如文案不写死预留多语言、表结构预留 `workspace_id` 或状态枚举扩展]

## 8. 第一版验收规则 (Verifiable v1 Acceptance Criteria — 触发条件 + 动作 + 可观测结果)
*（不以 AI 口头说“完成”为准，按 `当 [前置/触发] → 系统应 [动作/落库] → 若异常则 [兜底]` 逐条实测打钩）*
- [ ] 核心闭环实测：当 `[角色+前置条件]` 执行 `[具体输入操作]` 时，系统应 `[预期可见输出 + 数据库精确状态变化]`
- [ ] 边界与失败兜底实测：若 `[非法输入 / 无权限 / 第三方超时]`，系统应 `[明确提示 + 状态不脏不崩]`
- [ ] 范围纪律检查：未混入第 2 节“当前坚决不做”的越界功能与死代码
```

---

## 2. 6-Element Feature List & One-Way Document Index (`docs/feature-list.md`)

Follow a **strictly one-way acyclic document graph**: `project-charter.md → feature-list.md → docs/features/<complex-module>.md`. Keep private commercial/budget plans in `.gitignore`-excluded `dev-docs/` so business secrets never leak to public repos.

```markdown
# Feature List & Boundary Specification (`docs/feature-list.md`)

> Derived from `docs/project-charter.md`. Complex state machines link one-way to `docs/features/*.md` (no circular references).

## 1. Feature Matrix (6 Mandatory Elements Each)

### F-01: [Feature Name] *(Macro-Stage: v1 MVP)*
1. **使用角色 (Actor)**: [Who triggers and sees this]
2. **输入信息 (Inputs)**: [Required/optional fields, files, preconditions]
3. **输出结果 (Outputs & State Change)**: [Visible result + persisted data change]
4. **角色与权限边界 (Permissions)**: [Who can read/write; owner-only vs. admin]
5. **正常主流程 (Happy Path)**: `Step 1 → Step 2 → Step 3`
6. **异常与边界情况 (Edge & Failure Cases)**: [Empty input, duplicate submit, quota exceeded, external timeout]
- **复杂子模块独立文档索引 (Optional)**: → `docs/features/[e.g., rbac-or-order-state].md`

## 2. Coarse Macro-Stage Plan (先定大方向闭环，栈锁定前不拆代码细节)
- **Stage 1 (v1 Core Loop MVP)**: [Complete end-to-end user value loop—never "login-only" half-loops]
- **Stage 2**: [Next complete business loop]
```

---

## 3. Ready-to-Use Kickoff & Splitting Prompts (原版高价值立项提示词)

- **“要不要做”反面可行性论证**:
  > “请根据查到的资料分析，这个项目我有没有必要做？哪些理由有证据，哪些只是猜测？别只替我找支持它的理由，也把做不下去的地方（现有替代方案、获客信任门槛、上线后持续API/运维成本）说清楚。”
- **6 要素功能清单与复杂模块外链拆分**:
  > “请根据立项文档，输出一份详细的功能清单（`docs/feature-list.md`）。请逐个功能说明：给谁用、需要哪些输入、产生什么结果、涉及哪些角色和权限、正常流程是什么、有哪些异常和边界情况。如果某个功能特别复杂（如角色权限、订单状态流转），请单独写成一份独立文档，并在功能清单里留单向索引指过去。先不要写代码。”
- **粗粒度大阶段闭环划分**:
  > “请根据功能清单，把开发拆成几个大的阶段。第一阶段必须是一个能跑通核心业务闭环的最小可用版本（MVP）。请说明每个阶段包含哪些功能、为什么这么排。先只给大的阶段划分，不要现在就细化到具体代码实现细节。”

---

## 4. Initial `AGENTS.md` Charter Pointer (立项期宪法锚点)

```markdown
## Project Scope & Charter Governance

1. **Charter First**: Read [docs/project-charter.md](docs/project-charter.md) (and link `docs/feature-list.md` once created) before designing pages, schemas, or APIs. Keep every implementation aligned with the target user, core flow, and v1 MVP goal defined there.
2. **Respect v1 Non-Goals**: Never implement features listed under "Deferred (v2+)" or "Explicit Non-Goals" without explicit user approval and updating [docs/project-charter.md](docs/project-charter.md) first.
```
