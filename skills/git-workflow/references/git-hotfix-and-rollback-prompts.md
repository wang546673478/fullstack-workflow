# Git Workflow, Mid-Feature Hotfix & Post-Release Rollback Prompts

Use these ready-to-send prompts for daily Git governance (`Ep22`), mid-feature production hotfixes (`Ep60`), and post-release incident rollback decisions (`Ep62`).

---

## 1. Daily Git Audit & Safe Local Rollback Prompts (`Ep22`)

- **Sub-Stage Pre-Commit Report (Stop Before Committing)**:
  > “请对照当前实施真源文档汇报本子阶段完成情况：完成了什么、修改/新建了哪些文件、有无漏做或多做、跑了哪些验证及真实输出。列出本次准备纳入 Git 提交的精确文件清单（排除密钥、临时文件与 `dev-docs/`），**先不要执行提交**，等我确认。”
- **Local Drift Audit Before Any Git Rollback**:
  > “我怀疑当前代码已经偏离需求，**先不要执行任何 Git 回滚或重置**。请审计：1. 对照实施真源文档说明偏离了哪些点；2. 列出最近几次 Git 提交各自改了什么；3. 找出损失最小、最接近正确状态的提交点，说明回退会丢掉哪些未保存改动，以及能否只局部恢复单个文件/模块。我确认方案后再动手。”

- **Multi-Worktree & Milestone Closeout Read-Only Audit**:
  > “准备阶段收口/推送前，先只读盘点全局 Git 状态：列出当前全部本地分支与 `git worktree list` 工作树（确认无遗落在旁路 worktree 的未合并改动），区分【当前本地提交 SHA vs 发版 Git Tag vs 线上实际运行版本】，复核远端分支最新 SHA、私密仓库属性及待推文件清单（零密钥、零 `dev-docs/`），确认无误后再提交我批准推送。”

---

## 2. Mid-Feature Urgent Production Hotfix 4-Prompt Sequence (`Ep60`)

1. **Save Feature WIP & Confirm Exact Live Prod Base**:
   > “线上正式版出了紧急 Bug，我要暂停手头新功能去急修，先别动生产环境。先把当前开发分支里改过和新建的有效文件做一次本地提交存档（排除密钥与临时垃圾）。随后核查部署记录与 Git 标签，确认出事时和当前线上实际运行的版本号，告诉我急修该以哪个版本为起点。”
2. **Cut Isolated Branch / `git worktree` & Verify Non-Prod Runtime**:
   > “以确认的线上正式版 Tag 为起点，拉一条独立急修分支（若当前目录依赖或服务不方便切分支，在旁边新建独立 `git worktree` 工作目录），确保新功能半成品零混入。在本地启动复现前，**先核对 `.env`、容器配置和启动参数，确认数据库、支付、短信均指向测试环境或本地挡板，绝不连生产库调试**。隔离确认后再复现查因，先用大白话告诉我方案再改代码。”
3. **Anti-Smuggling Diff + Clean Build Release**:
   > “急修测通后，对比急修起点检查所有修改文件及 `git status` 未跟踪新文件，确认零夹带新功能半成品，清理构建缓存，核对提交号 ↔ 测试版本 ↔ 待发布包完全一致，给出上线步骤、检查办法及恢复此前临时关停开关的清单，我确认后发布。”
4. **Sync Fix *Effect* Back to Feature Branch (Check Business Clashes!)**:
   > “线上急修已发完，现在切回新功能开发分支同步急修改动（**严禁直接复制文件硬盖**）：未重构处走 Git 合并，已重构处按新结构补齐等效修复。**即使 Git 没报代码冲突，也必须核查急修加的限制与正在做的新功能是否存在业务规则打架**，有冲突先用大白话问我拍板。同步后把修好的 Bug、新功能和共用老功能三方联测一遍。”

---

## 3. Post-Release Crash: Rollback vs. Fix-Forward 4-Prompt Sequence (`Ep62`)

1. **Step 1 — Stop Bleeding & Read-Only Live State Check**:
   > “刚发完新版线上出故障了！**严禁直接修改生产代码、配置、数据库或盲点一键回滚**。先在只读范围内帮我摸清现场（缺信息告诉我怎么脱敏查看）：1. 故障开始时间与受影响用户/功能；2. 前后端各自实际在跑的版本；3. 环境变量变动；4. 数据库迁移执行到了哪一步；5. 定时任务、队列及支付/短信外部调用是否已发生。若错误扣款或脏数据仍在扩大，先列出利用现有开关/暂停定时任务的临时止血步骤供我确认。”
2. **Step 2 — Check the 4 Rollback Security Gates**:
   > “先别回退，用事实证据逐项核查**旧版回退四道安检门**：1. 平台上现成旧版构建产物还在不在，前后端及已发出的 App/小程序客户端能否配套兼容？2. 当前平台回退是保留最新环境变量还是恢复旧快照，期间改没改过变量名或轮换过数据库/第三方密钥？3. **数据库与新版已写入的真实用户数据是否兼容旧代码**（新增字段是否有数据库层默认值、有无改名/删列/新枚举/新缓存队列格式）？4. 切回旧版会不会导致定时任务重复扣款/发短信，或重新暴露本次修掉的高危漏洞？”
3. **Step 3 — 4-Path Trade-Off & Step-by-Step Runbook**:
   > “结合影响范围和四道安检门结果，用大白话对比四条路在当前现场的可行性与风险：**① 直接回退旧版 ② 局部关停故障功能再向前修 ③ 直接加急向前修复 ④ 紧急挂维护页并停后台任务止血后再向前修**，给出唯一推荐。我选定后，输出包含现场日志/备份留存、每步预期结果、异常立刻停手条件及不触碰真实用户扣款的验证执行单。”
4. **Step 4 — Fault-Window Ledger Reconciliation & Post-Mortem**:
   > “线上已恢复稳定，先别改生产库。1) 针对故障时间窗口给我只读对账 SQL，盘点残缺数据、异常订单及与支付/短信外部流水对不上的记录（需补偿修正的先备份并由我拍板）；2) 切干净开发分支彻底修好根因；3) 将本次防线（如先加后删迁移、保留制品与版本标识）补入项目架构与发布规范。”
