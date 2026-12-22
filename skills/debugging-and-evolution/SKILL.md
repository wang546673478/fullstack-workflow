---
name: debugging-and-evolution
description: Breaks AI bug-fix "death loops" (3-strike rule), resolves feature regressions without breaking new work, evaluates module refactor vs. full rewrite scientifically, diagnoses live production errors & performance slowdowns safely (1-command read-only), and upgrades dependencies without lockfile explosions. Use when AI fails to fix a bug after 2-3 tries, adding a new feature breaks an old one, considering rewriting a messy project, troubleshooting 502/504/500 or slow production servers, upgrading packages, or when the user mentions "AI反复修不好bug", "老功能坏了", "想重写项目", "线上报错/越来越慢", or "升级依赖".
---

# Debugging, Production Triage & Safe Evolution (破除修 Bug 死循环、防回归、生产排障与演进)

When a project breaks or slows down, **panic-patching, blind `git restore`, "just make it work", and "let's rewrite from scratch" are the 4 deadliest traps**. Always **separate Diagnosis (`只读拿证据`) from Modification (`确认方案后最小范围修改`)**.

## 1. Break AI Bug-Fix "Death Loops" — 3-Strike Hard Brake (`Ep42`)

If **3 fix rounds fail** (or earlier if fixing A breaks B/C, or AI starts guessing): **STOP IMMEDIATELY**. Never say *"不管怎么改先让它跑通"* (AI will wrap errors in silent `try/catch` or infinite spinners!).
1. **Fresh Chat & Rebuild Phase SSOT**: Close the polluted chat context, open a **new chat**, and reconstruct the feature's Phase SSOT separating *(a) doc+code verified facts*, *(b) doc-vs-code conflicts*, and *(c) open business questions*.
2. **Pin Repro & First Anomaly Boundary**: Lock exact repro steps (for flaky bugs, define a repeatable observation window—never invent fake repros!), record why all 3 prior rounds failed, and trace the call chain to the **first observable anomaly boundary**.
3. **3-Point Root-Cause Proof & External Outage Circuit Breaker**: A valid root cause **must simultaneously explain**: *(1) current symptom, (2) why it first appears at that boundary, and (3) why all 3 prior fixes failed*. Maintain a **Hypothesis Table**—and **halt agent retry loops immediately if an external platform/infra is down** (GitHub/CI outage, registry 5xx, expired vendor quota/keys, IP allowlists) so AI never burns quota self-debugging someone else's outage!
4. **Checkpoint, Minimal Surgical Fix & `Fix vs. Mitigation` Honesty**: Save a `pre-bugfix` Git commit, touch *only* proven lines (zero *"while I'm here"* refactoring), re-run repro + neighbor checks, and return to the Hypothesis Table if anything fails.
   - **`Fix (根因修复)` vs. `Mitigation (临时缓解)`**: Only changes that restore the broken underlying invariant count as a `Fix`. Defensive guards/fallbacks/retries that merely contain symptoms **must** be labeled `Mitigation (缓解)` with: *(a) residual risk, (b) what real errors it might mask, and (c) exact revisit/removal trigger*. If debugging disproves a baseline doc claim, self-correct the doc's `Correction Log` immediately.

## 2. "Added New Feature, Old Feature Broke" — 4-Step Regression Fix (`Ep59`)

Never slap symptom patches on the old feature or blind-restore whole files ([references/debug-ops-and-iteration-prompts.md](references/debug-ops-and-iteration-prompts.md)):
1. **Halt & Inventory All Diffs**: Verify test account/data wasn't simply dirtied; list `git diff` + **untracked `git status` files** + local DB/env changes since the last good commit.
2. **Prove Call-Chain Cause Against Stage SSOT**: Distinguish **Out-of-Bounds Edits** (pure accident vs. needed by new feature) from **Shared-Module Coupling** (new strict validation/schema added inside a shared component/API/table).
3. **Surgical Revert or Compatibility Split (2-Strike Stop-Loss)**: Whole-file restore *only* if 100% unrelated; otherwise surgically revert bad lines or **split/branch shared logic** so both old and new rules coexist. Stop after 2 failed tries!
4. **Reset Dirty Test Data, Retire Old Entrypoints & 3-Way Retest**: Restore initial pre-failure test data, verify **old broken feature + new feature + all "same-boat" neighbors**, add to regression suite, and commit. Whenever a new route/service/column replaces an old entrypoint, record an explicit **Old-Entrypoint Retirement Note** (*remaining callers, compatibility window, and exact deletion condition*) so half-alive legacy paths never linger forever.

## 3. Never Blindly Rewrite From Scratch — 4-Step Evaluation (`Ep43`)

*"Code is messy"* is a feeling, not evidence; blind rewrites destroy undocumented working business rules and 3rd-party edge fixes.
1. **3-Tier Evidence Audit, Churn Hotspots & Total Cost Comparison**: Prove via concrete files/history (plus 30-day Git churn frequency via `git log --since="30 days ago" --no-merges --name-only`—files constantly colliding across parallel branches deserve priority splitting!) whether the issue is **Tier 1 (Local bug)**, **Tier 2 (Single tangled module/hotspot → refactor in-place)**, or **Tier 3 (Foundational data/premise wrong & total rebuild cost < in-place fix)**.
2. **Reusable Asset Inventory**: Tag every flow, schema, API contract, test, and module in the old repo as `继续复用` / `需要调整` / `明确放弃`.
3. **Keep Old Repo 100% Read-Only**: Open a **brand-new folder & session**; forbid mutating/moving old repo files so your reference and fallback stay intact.
4. **Phased Rebuild Plan**: Execute stage by stage with checkpoints (include data migration only if real live users exist).

## 4. Safe Live Production Incident & Slowness Diagnosis (`Ep48`, `Ep51`, `Ep53`, `Ep54`)

1. **Active Bleeding First**: If duplicate charges or data leaks are happening live, trigger human-approved stop-loss first.
2. **3-Layer Error Triage + 3 Silent Killers (`Ep48`)**:
   - *No HTTP code (Browser text)*: `Connection Refused` (Nginx down/port closed), `Timed Out` (Cloud Security Group / OS Firewall drop), `IP not found` (DNS), `CERT_*` (90-day SSL expired).
   - *Nginx Gateway*: `502` (backend crashed/port mismatch), `504` (slow DB/upstream hang), `404 on SPA refresh` (missing `try_files`), `403` (file permissions).
   - *App*: `500` (read app error log stack trace), empty/white screen (`F12` Network/Console).
   - *Multiple unrelated features failing erratically*: Check **Disk 100% full**, **RAM OOM killer**, and **DB connection pool exhaustion** first!
3. **1-Command Read-Only Prod Discipline (`Ep51`)**: Prefer human-relayed **single read-only commands** (explaining target, zero-write/resource safety, and expected output beforehand). Never give direct `root`, DB-write, or `docker`-group SSH; bound all `tail`/SQL reads; reproduce in isolated Test env; re-authorize repair via an **Incident Audit Doc**.
4. **"Getting Slower Over Time" (`Ep54`)**: Check if AI used a **plain `.json` file as a business DB** (migrate to real DB!), fake frontend-only pagination dumping 30k rows, missing slow-query indexes, **N+1 queries**, or synchronous LLM/email calls blocking web threads. Measure segmented timings into a `Performance Audit Doc`, load-test **only in isolated Test env**, and verify both speed AND identical business output/permissions after fixing one bottleneck at a time.

## 5. Safe Dependency Upgrades (`Ep50`)

Upgrade **only** for a real CVE, hit bug fix, runtime incompatibility, or required feature—never *"upgrade all to latest"*:
1. Read-only audit + official migration doc check → group into one minimal reversible **Upgrade Unit**;
2. Isolate uncommitted work, record **pre-upgrade test baseline**, and cut an upgrade branch;
3. Update **without deleting lockfiles or passing blind `--force`**; audit actual version diff, transitive avalanche, engine requirements, and warnings *before* adapting code;
4. Verify target fix + impacted features + **production build artifact** before committing.
