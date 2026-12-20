---
name: deployment-and-ops
description: Guides cloud server/domain/ICP preparation, Dev/Staging/Prod environment separation, Native vs. Docker vs. Panel (1Panel/Baota) deployment, "works locally fails online" 5-layer troubleshooting, and 5-pillar post-launch routine operations & backups. Use when deploying a web app, backend, or database online, configuring Nginx/HTTPS/Docker/panels/servers, fixing local-vs-production environment bugs, or when the user mentions "部署上线", "买服务器/域名备案", "服务器黑屏/宝塔/1Panel", "Docker部署", "本地正常上线报错", or "上线后运维/备份".
---

# Deployment, Environments & Routine Ops (项目部署上线、环境隔离与日常运维)

Deployment is not *"getting it running once"*—it is choosing an architecture **a solo builder can maintain, back up, upgrade, and rescue (`看得见、管得住、出了问题接得住`)**. Never use home PCs or intranet tunneling (`内网穿透`) for production (sleeps, tiny upload bandwidth, exposes personal PC, violates ICP filing rules).

## Workflow

### Step 1: Lock Network, Domain/ICP & 3 Pre-Launch Foundations (`Ep23–25`, `Ep27`, `Ep39`)
1. **Compliance & Naming Parallel Track**: Lock product name early (check App Store/trademark collisions). Trace `Target Users → Server Region (Mainland vs. Overseas) → ICP Filing (1–3 wks) / Software Copyright`. Remember: **even pure Apps & Mini-Programs require an ICP-filed domain + HTTPS** for API calls on Mainland servers. Prefer `.com`/`.cn`, watch renewal price traps, add `@` and `www` `A` records, and lower DNS `TTL` ahead of migrations.
2. **Fix 3 Foundations AI Defaults Wrong**:
   - **DB Engine**: Replace single-file **SQLite** with **PostgreSQL or MySQL** for any multi-user online app.
   - **DB Placement**: Prefer Managed Cloud DB (RDS); if co-located on one server, enforce **automated off-server backups + verified restore drill**.
   - **Media Storage**: Route user images/audio/video to **Object Storage (OSS/COS/S3)**—never pile media on local server disk or DB `BLOB`s.

### Step 2: Enforce Dev / Test (Staging) / Prod Separation (`Ep39`, `Ep47`)
Use **one codebase + externalized `.env` config** (prod secrets live on server only, never in Git):
- **4 Mandatory Separations**: Separate **Database**, **3rd-Party Keys** (sandbox vs. live), **Base URLs**, and **`Debug Mode`** (`OFF` in Prod!).
- **Budget Single-Server Test + Prod Co-location**: Allowed only when isolated across **(1) Separate domains & folders/containers**, **(2) Separate DBs & DB accounts + upload/log paths**, and **(3) Separate OS users & disabled real-user notifications/charges in Test crons**, with strict CPU/RAM/log caps on Test.

### Step 3: Pick Maintainable Deployment Mode & Pass 4 Port Gates (`Ep33–35`, `Ep40`)
Recommend **ONE** primary mode tailored to the user ([references/deploy-and-ops-playbooks.md](references/deploy-and-ops-playbooks.md)):
- **Control Panel (1Panel / 宝塔 — Recommended for non-technical solo builders)**: Visual GUI shell over Native/Docker for logs, 1-click SSL, backups, and firewall—harden with unique strong password, custom entry path, 2FA, official installer only, and minimal plugins.
- **Native Linux (`Nginx + Runtime + systemd/PM2`)**: Great for understanding dependencies; run services non-root, and **rotate root SSH password immediately** if ever shared during setup.
- **Docker & Compose (Guard 5 Deadly Pitfalls)**:
  1. Mount persistent **Volumes** for DB/uploads (and still run off-server backups!) + run a **delete-and-rebuild persistence test** before launch;
  2. Never publish DB/Redis via `-p 3306:3306` (**Docker `-p` injects `iptables` bypassing `ufw`!**);
  3. Never hot-edit via `docker exec` (commit fixes to `Dockerfile`/`compose.yaml`);
  4. Avoid `privileged`, `network_mode: host`, and `docker.sock` mounts;
  5. Set container **CPU & memory limits**.
- **Cutover Gateways**: Reconcile all **4 Port Gates** (`App 127.0.0.1 vs 0.0.0.0` + `OS Firewall` + `Cloud Security Group` + `Docker -p` → public sees only `80`/`443`). Resolve DNS `A` record *before* requesting Let's Encrypt SSL, and enable **90-day SSL auto-renewal + calendar reminder**.

### Step 4: "Works Locally, Fails Online" 4-Step Protocol (`Ep46`)
*Same Artifact + Same Running Ground + Same Data = Same Behavior.* Stop guessing in local business code ([references/deploy-and-ops-playbooks.md](references/deploy-and-ops-playbooks.md)):
1. **Verify Running Version**: Check un-restarted processes, multi-replica drift, or frontend updated while backend deploy failed.
2. **10-Item Read-Only Diff**: Check **build-time baked frontend env vars (`VITE_`/`NEXT_PUBLIC_` require rebuild!)** vs. runtime backend env, OS/runtime & lockfile, working dir/Linux case-sensitivity/write permissions, external IP allowlists/SSL, and unapplied migrations or dirty real data.
3. **Isolated Reproduction**: Reproduce exact failure in local/Test with test keys & sanitized data *before* writing the minimal fix.
4. **Versioned Release & Startup Env Guard**: Ship stamped build artifact + add fail-fast startup env validation + `.env.example`.

### Step 5: 5-Pillar Post-Launch Routine Operations (`Ep38`, `Ep40`)
Set up on launch day: **(1) External `/health` uptime alert + Log Rotation** (prevent 100% disk freeze), **(2) Boot auto-start (`systemd` / Docker `restart: unless-stopped`) + sealed Prod Git Tags**, **(3) RPO/RTO off-server 4-target backups** (DB + uploads + app data + encrypted configs) **with a real restore drill**, **(4) Domain/90-day SSL expiry alerts & staged security patching**, and **(5) Cloud billing + AI/SMS/OSS quota circuit breakers**.
