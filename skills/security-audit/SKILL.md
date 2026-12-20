---
name: security-audit
description: Audits and hardens application and server security using strict read-only-first evidence workflows—covering API auth/RBAC/IDOR, input/mass-assignment/injection defense, secrets/log redaction/CVE checks, 8-vector attacker penetration testing, Native/Docker/Panel server hardening ("4 Server Doors"), and a 3-round triage protocol for AI security scan reports. Use when auditing code or server security, running pre-launch security checks, handling red "high-risk" AI scan warnings, or when the user mentions "安全审计", "部署安全", "防越权/防注入", "服务器安全/端口暴露", or "AI说代码有安全问题".
---

# Security Audit & Server Hardening (全方位安全审计、攻防验证与服务器锁四门)

**"Works Normally" ≠ "Secure"**: Normal functionality only proves valid requests succeed; security is proven solely by **whether illegitimate requests are blocked**. Never answer *"没问题，已经做了安全处理"*. Every finding or sign-off must prove 4 things in plain language: **Where the risk is → What rule governs it → Exact file/middleware enforcing it → Verification evidence**.

**Iron Rule — Separate Inspect (`查`) from Modify (`改`)**: During any security scan or server check, **modify zero lines of code, config, firewall, or running services**. Deliver an evidence-graded list first, get human approval, then fix **one root-cause unit at a time**.

## Workflow

### Layer 1: API, Auth, Ownership & Business Logic Audit (`Ep17`)
1. **Untrusted Frontend Inputs**: Re-validate/re-calculate all critical business fields (`price`, `amount`, `quantity`, `role`, `user_id`, `status`, `stock`) on the backend—never trust hidden fields or client math.
2. **AuthN vs. AuthZ & Anti-IDOR**: Enforce password hashing + strength/rate-limit rules across all 5 entrypoints (register, login, change/reset password, admin init). Define an explicit **System Permission Table** blocking both **Vertical Escalation** (user → admin API) and **Horizontal IDOR** (User A mutating ID to read/edit/delete User B's record).
3. **Native Injection Defense & Zero Over-Defense**: Use framework ORMs, parameterized queries, and field allowlists (never custom regex SQL filters or string concatenation); avoid unreachable "dead-code" duplicate checks behind auth middleware.

### Layer 2: Config Secrets, Log Redaction, CVEs & DB Safety (`Ep18`)
- **4 Secret Rules**: Zero hardcoded secrets in source → `.env.example` placeholders only → runtime env injection → **mandatory revocation & rotation** if any real key ever touched code or Git history (deleting text is NOT enough!).
- **Log Masking**: Never log passwords, tokens, keys, full phone/ID numbers, or raw payment payloads.
- **Dependency CVEs & Atomic DB Ops**: Audit auth/network/crypto/upload/DB packages against current security advisories (mark uncheckable offline items `UNVERIFIED`), enforce `deleted_at` soft-deletes on core records, and wrap multi-table writes in atomic transactions.

### Layer 3: 8-Vector Offensive Penetration Audit (`Ep29`)
Switch persona from developer to **attacker** ([references/audit-playbooks-and-prompts.md](references/audit-playbooks-and-prompts.md)): combine static source review with **runnable local/staging exploit test scripts** probing: *(1) Horizontal IDOR, (2) Vertical privilege escalation, (3) Forged/missing auth tokens, (4) Mass-assignment (`role=admin`, `price=0`, negative amounts), (5) SQL/command/XSS injection, (6) Direct API bypass of UI checks, (7) Sensitive fields leaked in JSON responses, (8) High-frequency brute-force/rate-limit bypass*. **Output reproduction report only—do not edit code yet!**

### Layer 4: Deployment Mode & Post-Launch "4 Server Doors" (`Ep36`, `Ep37`)
Give the user **small read-only server commands** first and reconcile OS Firewall + Docker published ports + Cloud Security Group:
- **Lock the 4 Server Doors**:
  1. **DB & Cache (`3306`/`5432`/`6379`)**: Bind `127.0.0.1` or private VPC only—**never** temp-open DB to `0.0.0.0` for debugging, and watch out for Docker `-p` bypassing `ufw`!
  2. **SSH (`22`)**: Verify SSH Key login works **while keeping current SSH + Cloud VNC rescue console open** → then disable password login & direct `root` remote login.
  3. **Public Web Root**: Ensure `/.env`, `/.git`, `.log`, and `.sql` backups return `403`/`404` externally.
  4. **Deployment Hygiene & Ports**: Public internet sees only `80`/`443` (note: volumetric DDoS still requires upstream CDN/Cloudflare WAF); non-root service/container execution, Docker CPU/RAM limits, no `/var/run/docker.sock` mounts, strong Panel password + 2FA, and LTS security patches.

### Layer 5: 3-Round Triage When AI Security Scans Scream "High Risk" (`Ep41`)
Never say *"把所有红色高危全修了吧"* (breaks working features on false positives!). Enforce 3 rounds ([references/audit-playbooks-and-prompts.md](references/audit-playbooks-and-prompts.md)):
- **Round 1 (Read-Only Baseline Ledger)**: Lock Git SHA + scanner version/command; classify every item strictly into `已证实` / `待核实` / `当前范围内未发现` / `未检查` in a **private non-public** audit doc.
- **Round 2 (Framework/SDK Doc Proof & Root-Cause Merge)**: Dismiss via *"framework protects it"* **only** by proving framework version + active project config + actual data path. Group confirmed issues into **Repair Units by shared root cause** (not by file) and add business-flow IDOR gaps scanners missed.
- **Round 3 (1 Repair Unit at a Time + 3 Closure Proofs)**: Audit Git history for leaked secrets → cut security branch → answer **4 plain-language questions** (*plan, >=2 alternatives & trade-offs, blast radius, click-by-click manual retest steps*) → get user nod → fix 1 unit → prove *(1) exploit blocked, (2) scanner clean, (3) manual retest green*.
