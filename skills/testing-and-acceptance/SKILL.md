---
name: testing-and-acceptance
description: Enforces closed-loop functional testing, anti-fake-test fault injection, tombstone/temp code cleanup, 12-point pre-launch master checks, and 4-gate real-user release acceptance (exposing skipped/mocked green tests, 3-state IDOR checks, and verify-to-release SHA consistency). Use when writing or auditing tests, cleaning up pre-launch dead/debug/temp code, running pre-launch checklists, verifying "all tests passed" before release, or when the user mentions "测试闭环", "后端测试", "清理垃圾/墓碑代码", "上线前自检", or "测试全绿敢不敢发版".
---

# Testing, Cleanup & Release Acceptance (测试闭环、清墓碑代码与四道发版验收门)

**"All Green Tests" ≠ Ready to Ship**: Something unproven is unfinished (*"不能证明通过的东西，就是没做完"*). AI tests suffer from tunnel vision, tautological fake assertions, skipped cases, and heavy Mocks that miss broken real-DB queries or missing auth. Follow this 4-stage pipeline before launching or shipping feature releases.

## Workflow

### Stage 1: Human Zero-Code Closed-Loop Walkthrough First (`Ep28`)
Before running AI test suites, guide the user through **3 quick manual journeys** on real test data (**Functional Closed Loop** = checking actual DB/balance/stock/status outcomes, never trusting a UI *"Success!"* toast):
1. **Main Path + Exact Math/State Result**: Verify cents deducted, inventory decremented, and final list/detail states match.
2. **Crooked Paths (`走歪路`)**: Test logged-out direct URLs, `0`/negative/huge numbers/special chars, and mutating IDs in URLs.
3. **Implicated Neighbors (`顺手点被牵连功能`)**: Re-click every feature sharing components, tables, or money/auth flows with recent edits.

### Stage 2: Risk-Prioritized AI Regression Net & Fault Injection (`Ep29`)
1. **Prioritize Real E2E / Golden Click Parity Over AI Unit-Test Bloat**: AI-written unit tests often merely restate AI's own assumptions (and AI may weaken them to pass). Invest primary test budget in **end-to-end (E2E) black-box / Golden Click Parity flows** + deterministic architectural guardrail tests on high-blast-radius domains (orders, payments, stock, auth/roles, deletions)—prune tautological unit tests on trivial static code.
2. **3 Categories, Result Assertions & High-Risk Precondition Isolation**: Cover *(a) Normal + exact calculation/DB mutation*, *(b) Boundaries (`0`, negative, max overflow, last-item concurrency)*, and *(c) Exceptions/illegal inputs*. Ban lazy `status == 200`-only assertions. **Isolate non-target preconditions** in regression tests (e.g., when testing a disabled payment/chain switch, keep user balance & stock valid so an unrelated insufficient-stock error doesn't create a false pass!).
3. **1-Command Regression Net, Skip Downgrade & Fault-Injection Proof (`防假测试`)**: Wire a single test command, then **deliberately inject a temporary bug into business logic** (e.g., wrong fee math) and prove the test turns **RED** before restoring code (*a test that never fails equals zero test*). **Any `skipped` test in an exit-0 suite downgrades verdict to `PARTIAL`—never full `PASS`.**

### Stage 3: Purge "Tombstone Code" Without Touching 2 Redlines (`Ep30`)
**List first, never auto-delete!** Sweep the repo for AI's 5 leftover hazards: *(1) one-off temp tests, (2) debug prints, (3) **unauthenticated temporary test/seed endpoints** (critical backdoor!), (4) hardcoded fake users/orders, (5) single-use scripts*.
- **2 Sacred Redlines (Never Delete)**: Keep **formal automated regression tests** and **intentional operational audit logs** (`timestamp, user, action, success/failure reason`, zero secrets) on critical paths. Re-run the regression suite after cleanup.

### Stage 4: Pre-Launch Master Check & 4-Gate Release Acceptance (`Ep31`, `Ep61`)
Before deploying (details & verbatim prompts in [references/checklists-and-prompts.md](references/checklists-and-prompts.md)):
1. **Gate 1 — Lock Git SHA, 5-Category Convergence & Frozen-Tree Hygiene**: Commit cleanly, lock Commit SHA, and run a **Bidirectional Spec ↔ `git diff` Convergence Audit** flagging 5 gaps: `Missing`, `Partial` (missed callers/error branches), `Contradictory`, **`Unattributed/Orphaned diff` (rogue edits with no Spec/Plan basis)**, and `Stale/Wrong-SHA evidence`. Show raw `Total/Passed/Failed/Skipped` output (any non-zero `skipped`/`ignored` downgrades verdict to `PARTIAL`), audit test diffs (**ban silent test deletions, `skip`s, or loosened assertions!**), list every **Mock / Test Double**, and **never write tracked receipt/doc files after running tests** (mutating the Git tree invalidates SHA verification!).
   - **Tier-2 High-Risk Independent Review** (money/auth/migrations/large refactors): Before Gate 2—and **before** marking Stage/Progress SSOTs `Done`—spawn an independent grader (`invoke_subagent` with **`Model: "pro"`**—never fast-model `inherit`), feeding *only* Spec + `docs/vision.md` + `git diff` + touched files, and requiring real `exit 0` from `scan_repo_context.py --verify-ready`, `run_guardrails.py --root . --diff-range <base>..HEAD` (including full 3-tier topology DAG & all `.py`/`.rs`/`.tsx` tests), and full test suites on the **exact final `HEAD` SHA** (any post-review commit requires re-running `run_guardrails.py`).
2. **Gate 2 — Real Test-DB Persistence & 3-State Anti-IDOR**: Test dirty/mixed failure inputs against a real test DB, **restart/redeploy test service & check from another browser/device** to prove data/uploads aren't in volatile memory/container layers, and run **3-State Anti-IDOR** (Logged-out + Normal-window Account A vs. Incognito Account B [never two Incognito windows!] + raw backend HTTP calls across View/Edit/Delete/Admin).
3. **Gate 3 — Evidence-Graded 3-Table Triage**: Group every check into `Passed (有实证)` / `Failed` / `Unverified (仅跑过Mock或未实测)`. Any `Failed`/`Unverified` on core flows, money, or permissions = **NO-GO**. Deferred edge features must disable **UI entry + backend API + background crons together** under a new locked SHA.
4. **Gate 4 — Verify-to-Release SHA Consistency & Master Checklist**: Run the **12-Point Pre-Launch Master Check** (Dev/Prod separation, `Debug Mode OFF`, zero hardcoded secrets, OSS for heavy media, rate limits, operational logs). Any post-acceptance tweak invalidates sign-off; check platform Preview→Prod rebuild behavior, verify rollback rules, smoke-test live with a dedicated test account (never trigger real user deductions!), watch error logs, and seal a **Git Tag**.
