# Vibe Coding Full-Stack Skills Suite (全栈 Vibe Coding 零内耗工程化 10 件套)

一套专为 **AI 全栈开发（Vibe Coding）** 打造的轻量化、风险分层、证据驱动全局 Agent Skills 套件（兼容 **Antigravity / Claude Code / Codex / Cursor / Gemini CLI**）。

它融合了 **从 0 到 1 产品立项 → 前后端/数据库骨架先行 → 闭环测试与防假绿灯 → 安全锁四门 → 部署运维 → 线上迭代与排障急救** 的全生命周期方法论，以及 **风险分层写审分离（Risk-Tiered Independent Review）** 与 **零配置确定性门禁脚本**——**小改动零文书秒过，涉及钱/权限/生产库的高危改动强制证据闭环**。

---

## 核心特性 (Why This Suite?)

1. **严格渐进式披露（Progressive Disclosure，零 Token 浪费）**
   - 全部 10 个入口 `SKILL.md` 均严格控制在 **32～70 行以内**，重模板与提示词按需下沉到 `references/`，平时不占上下文窗口。
2. **风险分层执行（Tier 0 / Tier 1 / Tier 2）——拒绝官僚主义**
   - **Tier 0（≤3 文件小修小补，不碰库表/鉴权/金额/契约）**：零额外文档、零子代理，改完跑通测试即收口。
   - **Tier 1（常规模块开发）**：单份阶段实施真源文档（`docs/stages/stage-N-ssot.md`）追踪 `Baseline → Spec → Plan → Task → Evidence`，拒绝维护双倍 `*-history.md` 废话账本。
   - **Tier 2（高危改动：支付/计费/库存/RBAC/生产库表迁移/大规模架构重构/正式发版）**：强制唤醒 **写审分离独立挑刺子代理（Writer-vs-Grader）**，**锁死高阶推理模型（`Model: "pro"`，严禁快模型继承自审）**，只喂 `Spec + git diff + 被改源码` 并强制实跑只读门禁贴退出码，专抓并发竞态、零引用空壳、旁路报错假绿灯与无需求依据的野生改动。
3. **不造轮子：100% 开源硬门禁自动补装 + 2 个极简 AI 专属防翻车脚本**
   - **开源社区硬门禁装配清单（`fullstack-workflow/references/oss-guardrail-configs.md`）**：拒绝手写脆脆弱弱的多语言正则/图算法脚本，全量采用社区一线开源工具并锁死 `ERROR` / `-F` 硬阻断（严禁降级 `warn`）——**`lefthook`**（本地 `.bin` 秒级暂存整文件硬门禁，碰到的老文件同批改净）、**`gitleaks`**（必装密钥扫描）、**`Clippy` (`excessive-nesting-threshold = 6` + `cognitive-complexity-threshold = 30`) / `Oxlint` (`max-depth = 4`) + `Biome` (`noExcessiveCognitiveComplexity` `.ts <= 20` / `.tsx <= 30` + `noBarrelFile`) / `Ruff` (`PLR1702` `preview = true` `--ignore-noqa`) + `complexipy`**（**重函数内控制流嵌套 `≤4` 与分层认知复杂度硬阻断，废除死板的单文件 500 行 / 单函数 150 行一刀切红线**，保扁平大单页 `≤800L` 与串行账本事务完整可读）、编译器原生 **`-F dead_code -F unused_imports`** 与 **`knip`**（通杀文件级与条目级 `#[allow]`/`#[expect]` 及死导出）、**`ls-lint`**（正则硬锁全源码根对称顶层目录白名单）、**`dependency-cruiser` / `cargo-modules` DOT / `tach`**（编译器/AST 级模块边界与无环 DAG，避开纯 `import type` 与结构体字段假自环）、**`jscpd` v5**（全仓源码 `<1s` Token 级查重）、**`ast-grep`**（跨语言 AST 负向规则）、**`lychee --offline`**（`lychee.toml` 离线毫秒级校验 `**/AGENTS.md` 与活真源文档死链及锚点）。
   - `fullstack-workflow/scripts/scan_repo_context.py`：<0.4 秒只读仓库画像 + **`--verify-ready` 内容指纹硬自检门禁**（防静态资源截断漏栈，按探测到的全部语言栈强校验开源 CLI、配置文件非空及关键规则未被降级为 `off`/`warn`、且 `.git/hooks/pre-commit` 非空壳；缺任何一项直接 `exit 1` 并吐出当前系统一键自动补装命令）。
   - `git-workflow/scripts/pre_commit_gate.py`：专补开源空白的 **AI 提交与范围审查硬护栏**（防 `staged=0` 空暂存假绿灯并支持 `--diff-range` 提交后 Pro 子代理复核、UTF-8/空格路径无死角、拦截半暂存 `MM`/`RM`、非零 `skipped`/`ignored` 假绿灯、SHA-256 冻树校验、`*[-_]part1` / `*[-_]remaining` / `*[-_]supplement` 机械切分、0 行空文件、**跨行 `#[allow]`/`#[expect]`/`oxlint-disable`/`biome-ignore` 消音、零真实定义转发薄壳（含 1 行伪变量绕过）、`>1200L` 上帝文件拦截**，以及基于完整前后文去 import 对比**自动豁免多行 `import/use` 路径同步、仅对实质逻辑改动 `21~30` 告警 / `>30` 硬阻断**的智能批次门禁）。
   - **造毒测试棘轮与持续进化（`tests/test_guardrails_and_skills.py` + `harvest_skill_signals.py`）**：内置 7 套隔离造毒与真实编译器回归测试（锁死渐进式披露长度、零私人路径泄露、零假阳性与全漏洞拦截，每次升级执行 `python tests/test_guardrails_and_skills.py` 永不退化），并附带 0-Token 本地会话踩坑信号收割脚本按 Rule-of-≥2 驱动持续校准。
4. **`engineering-manifest.json` 双端无损兼容（Mode A）与 4 步干净退役（Mode B）**
   - 当检测到老项目已绑定 [`engineering-workflow`](https://github.com/wang546673478/engineering-workflow) 时，既支持激活 **7 条硬兼容规则**在 Antigravity 与 Codex 间零摩擦共存，也支持按 **4 步干净退役协议**安全剥离运行期耦合文件、清理双份历史账本并收口到 `fullstack-workflow` 单一真源。

---

## 10 个全局 Skill 一览

| Skill 名称 | 阶段定位 | 核心职责与防坑能力 |
| :--- | :--- | :--- |
| **`fullstack-workflow`** | 总控路由 | 5 阶段新建流水线、Tier 0–2 风险分层、三端全乱老项目急救顺序、`engineering-manifest.json` 兼容桥 + `scan_repo_context.py` |
| **`project-kickoff`** | Phase 0 立项 | 禁提前写代码、“要不要做”反面成本论证、四态认知标签（防把 AI 建议当用户拍板）、8 维就绪即停问、单向无环立项文档与 6 要素功能清单 |
| **`frontend-skeleton`** | Phase 1 前端 | 运行场景与第一屏标杆锁定、框架与 UI 库分离、Design Tokens **反向使用禁令**（去 AI 塑料感）、`services/` DTO 适配层与存量补骨架 |
| **`database-design`** | Phase 2 数据库 | 业务对象先行、3NF + 历史快照论证、金额禁 `FLOAT`、`BIGINT→string` 契约、**已上线生产库变更四步法** + `tbls`/`Atlas`/原生 `--schema-only` |
| **`backend-skeleton`** | Phase 3 后端 | 单一成熟框架锁定（禁多选摇摆与幻觉包）、最小可运行“四条线”、**7 步证据化验收（11 类真实 JSON 响应 + 运行证据包）** 产出 `backend-ssot.md` |
| **`testing-and-acceptance`** | Phase 4 测试验收 | 人工功能闭环走查、故障注入**防假测试**、清“墓碑代码”（保回归测试与运行日志两条红线）、5 类双向收敛审计与 **四道发版验收门** |
| **`security-audit`** | Phase 4 安全 | 查改分离铁律、服务端重算与三态防越权（IDOR）、密钥吊销轮换、8 向量攻击者渗透验证、**服务器锁四门**与 AI 高危扫描三轮去伪 |
| **`deployment-and-ops`** | Phase 4 部署运维 | 域名/HTTPS/ICP 备案链（含纯小程序/App 后端）、Dev/Test/Prod 四隔离、面板/原生/Docker 五防坑、“本地正常上线报错”排查与上线后 5 支柱运维 |
| **`git-workflow`** | 全程 Git 防线 | 首提 `.gitignore` 与 `dev-docs/` 商业机密隔离、新功能做一半**线上急修 `git worktree` 分流**、发版翻车 **回退 vs 向前修四道安检门** + `pre_commit_gate.py` |
| **`debugging-and-evolution`** | Phase 5 排障演进 | **3 轮修不好立刻停手换新会话**（三点根因验证法）、加新坏老 4 步防回归、`Fix` vs `Mitigation` 诚实分标、重构 vs 重写评估、单命令只读线上排障与依赖升级 |

---

## 快速安装 (Installation)

### 方式一：使用 `npx skills` 一键安装（推荐）

```bash
npx skills add wang546673478/fullstack-workflow
```

只安装其中某一个子 Skill（例如 `database-design`）：

```bash
npx skills add wang546673478/fullstack-workflow --skill database-design
```

### 方式二：克隆仓库并运行零依赖 Python 安装脚本

```bash
git clone https://github.com/wang546673478/fullstack-workflow.git
cd fullstack-workflow

# 默认安装到 ~/.agents/skills（Antigravity / Claude Code / Cursor 通用）
python install.py

# 同时安装到 ~/.agents/skills 和 ~/.codex/skills（Codex CLI）
python install.py --target all
```

---

## 怎么触发使用？

安装后全局自动生效，直接用自然语言对话即可按需路由（无需死记口令）：

- **从零做新项目**：*“我想做一个 [某某产品]，先别写代码，帮我立项梳理需求。”*（自动触发 `project-kickoff` → `fullstack-workflow`）
- **单点搭骨架 / 建表**：*“帮我搭前端骨架”* / *“根据流程设计数据库表”* / *“按 7 步法验收后端骨架”*
- **救治乱成一团的老项目**：*“这是一个现成老项目，前后端数据库都有点乱，先只读体检盘点现状，按急救顺序稳住。”*
- **发版前把关**：*“准备上线了，做一轮测试闭环、清墓碑代码、四道发版门验收和安全锁四门检查。”*
- **救火排障**：*“这个 Bug AI 改了三次还没好，停手按三点根因法排查”* / *“新功能做一半线上出急病了，带我走热修分支”*

---

## License

[MIT](./LICENSE)
