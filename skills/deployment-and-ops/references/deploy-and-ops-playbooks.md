# Deployment, Local-vs-Prod Diff & Routine Ops Playbooks

Use these checklists and verbatim prompts across **Steps 1–5** of `deployment-and-ops`.

---

## 1. Deployment Mode Selection & Docker Read-Only Audit Prompts (`Ep34`, `Ep35`, `Ep40`)

- **Single Best Deployment Path Recommendation (`Ep40`)**:
  > “我的产品形态是 `[填写产品]`，后续主要靠我自己维护，我不会读代码。请按‘出了问题我能不能自己查日志、自己备份恢复和更新’的标准，在原生、Docker、可视化管理面板（1Panel/宝塔）里给我**唯一一个**主推荐方案，并说明其他方式为什么不适合我。现在只做判断，别动服务器。”

- **Docker Pre-Deploy Read-Only Audit & Persistence Check (`Ep34`)**:
  > “我要把当前项目用 Docker 部署到 Linux 服务器。先只做检查和方案，不改代码不部署：
  > 1. 盘点前端、后端、数据库、缓存、端口、定时任务及必须持久化的数据与文件；
  > 2. 给我少量只读命令检查服务器系统版本、CPU 架构、Docker/Compose 版本、磁盘与已占用端口，由我执行回传；
  > 3. 输出完整部署方案，必须回答三件事：(a) 容器删掉重建后数据库与上传文件会不会丢、怎么异地备份恢复；(b) 数据库/缓存端口是否仅在容器内网而不通过 `-p` 绕过防火墙暴露公网；(c) 更新翻车怎么精确回退上一版镜像；
  > 4. 逐项检查是否存在高权限运行、`network_mode: host`、挂载 `docker.sock`、未设 CPU/内存上限四类隐患。”

- **4-Gate Database Exposure Check (`Ep40`)**:
  > “请按四层只读检查我的数据库和缓存有没有暴露公网：1. 服务监听 `127.0.0.1` 还是 `0.0.0.0`？2. 系统防火墙规则；3. 云厂商安全组；4. Docker `-p` 是否把端口映射到了公网？只报告证据，先不改配置。”

---

## 2. "Works Locally, Fails Online" 4-Step Prompt Sequence (`Ep46`)

> **Trap Reminder**: Frontend `VITE_*` / `NEXT_PUBLIC_*` variables are baked into static JS bundles **at build time**—changing server `.env` and restarting will NOT update a frontend still calling `localhost`; you must rebuild with production config!

1. **Step 1 — Verify Live Running Version (Read-Only)**:
   > “本地正常线上报错，本轮不改任何代码。帮我核实三件事（每次只给我一条只读服务器命令并说明预期输出）：1. 本地当前代码版本；2. 线上实际运行的发布产物构建时间与对应版本（排查进程未重启或前后端只更了一半）；3. 若有多个副本，是否全部已更新。”
2. **Step 2 — 10-Item Local vs. Prod Read-Only Diff**:
   > “本轮不改代码也不变更生产服务器。生成本地与生产的 10 项只读对照表：1. 版本与构建产物（特别核查前端构建期写死的接口地址） 2. 操作系统与语言运行时版本 3. Lockfile 依赖锁定 4. 启动命令 5. 环境变量与读取时机 6. 工作目录、Linux 大小写敏感与上传/日志目录写权限 7. 端口与网络可达性 8. 数据库迁移是否已执行 9. 生产脏数据/空值差异 10. 第三方正式密钥、回调域名与 IP 白名单。拿到差异实证前严禁乱改业务代码。”
3. **Step 3 & 4 — Isolated Repro → Stamped Release + Startup Env Check**:
   > “基于已确认的环境差异，先在本地或隔离测试环境（仅用测试密钥与脱敏最小数据）证明修改前能稳定复现同一错误、修改后错误消失。验证通过后输出带明确版本号的发布方案，并补上启动阶段必填环境变量自检与不含机密的 `.env.example`。”

---

## 3. Tailored Post-Launch Maintenance SOP Prompt (`Ep38`, `Ep40`)

> “请只读检查当前项目、部署方式与我提供的生产环境信息（不要连接或修改生产服务器），按本项目真实情况整理一份上线后基础运维清单，分为：
> 1. **自动告警与防爆盘**：外部 `/health` 存活监控、日志轮转（Log Rotation）与磁盘/内存阈值告警、服务开机自启检查；
> 2. **备份与恢复演练（按 RPO/RTO）**：数据库、用户上传文件、持久化应用数据、加密核心配置四项的**机外异地自动备份**及定期恢复演练步骤；
> 3. **周期巡检（每日 / 每周 / 每月）**与**到期资产台账**（90天免费 SSL 证书自动续期复核、域名实名与续费、服务器续费、云账单与 AI/短信/OSS 额度熔断上限）；
> 无法从代码中确认的项单独列出来问我。”
