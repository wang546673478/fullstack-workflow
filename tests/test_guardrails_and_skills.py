#!/usr/bin/env python3
"""Permanent anti-regression & First-Principles v2.0 poison test ratchet for fullstack-workflow.

Run directly (`python tests/test_guardrails_and_skills.py`) or via `pytest`.
Covers:
1. All 10 `SKILL.md` progressive-disclosure budgets (30..70 lines, no stuffed mega-lines),
   zero private project/path leaks across tracked files, and offline `lychee` (`v0.24+` `anchor-only`) link integrity.
2. `MECHANICAL_SPLIT_RE` (`*[-_]partN`, `*[-_]remaining`, `*[-_]supplement`, `*[-_]extra`)
   and `SKIP_OUTPUT_RE` (`0 skipped` never false-positives; non-zero `skipped`/`ignored`/`todo` blocked).
3. Rust `#[cfg(test)] mod tests;` top-of-file safety, brace-accurate inline test stripping,
   modern `foo.rs` + `foo/` parent module entrypoints, FFI/macro files, multi-line `#[expect]`/`#[allow]`
   blocks, UTF-8 + spaced paths, `.mjs` coverage, forwarding-shell decoys, `>1200L` prod / `>1500L` test caps,
   `staged=0` block, and `--diff-range` range-scoped `gitleaks` mode.
4. Multi-line `import { ... }` / `use { ... }` caller-sync exemption vs. semicolon-chained code,
   strict `<=20` single-domain atomic batch blocks, and SHA-256 Frozen-Tree mutation detection.
5. Pillar 1 & 2 (`run_guardrails.py` + `scan_repo_context.py --verify-ready`): Control-Plane immunity
   against in-repo `ruff.toml` `per-file-ignores = ["PLR1702"]` hole-punching, rejection of ad-hoc
   non-delegating `lefthook.yml`, fake `exit 0` Git hooks, and Live Canary poison probes (`depcruise` SWC
   circular detection, `ruff --ignore-noqa` on `tests/`, `biome`/`oxlint`).
6. Dogfooding: runs Control-Plane `ruff` (`PLR1702 <= 4`, `--ignore-noqa`) and `complexipy` (`<= 20`)
   across ALL Python scripts in this repository (including `tests/`).
7. Pillar 3 (`Core -> Peers -> Shell` 3-Tier Topology Rust DAG): proves cohesive intra-domain sibling
   submodules (`catalog::personas <-> catalog::worldbooks`) and `Shell -> Core/Peers` (`hub -> repos + ports`)
   pass with **0 false positives**, while `Core -> Peer` layer inversions, `Peer -> Shell` upward imports,
   and sibling `Peers` cycles disguised behind `lib.rs` `pub use` re-exports are **100% blocked**.
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
FW_SCRIPTS_DIR = REPO_ROOT / "skills" / "fullstack-workflow" / "scripts"
FW_CONFIGS_DIR = REPO_ROOT / "skills" / "fullstack-workflow" / "configs"
SCAN_SCRIPT = FW_SCRIPTS_DIR / "scan_repo_context.py"
GUARD_SCRIPT = FW_SCRIPTS_DIR / "run_guardrails.py"
GATE_SCRIPT = REPO_ROOT / "skills" / "git-workflow" / "scripts" / "pre_commit_gate.py"

for _p in (str(FW_SCRIPTS_DIR), str(GATE_SCRIPT.parent)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import pre_commit_gate as pcg_mod
import run_guardrails as rg_mod
import scan_repo_context as src_mod


def _git(cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-c", "core.quotepath=false", *args],
        cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace",
    )


def _init_git(d: Path) -> None:
    _git(d, "init")
    _git(d, "config", "user.email", "ratchet@example.com")
    _git(d, "config", "user.name", "Ratchet")


class FullstackWorkflowRatchetTests(unittest.TestCase):
    def test_01_progressive_disclosure_zero_leaks_and_links(self) -> None:
        skill_files = sorted((REPO_ROOT / "skills").glob("*/SKILL.md"))
        self.assertEqual(len(skill_files), 10)
        for sf in skill_files:
            lines = sf.read_text(encoding="utf-8").splitlines()
            max_len = max(len(ln) for ln in lines)
            self.assertTrue(30 <= len(lines) <= 70, f"{sf.parent.name}/SKILL.md line count {len(lines)} outside 30..70")
            self.assertLessEqual(max_len, 1050, f"{sf.parent.name}/SKILL.md stuffed line ({max_len} chars)")

        private_tokens = [
            "tav" + "ern",
            "xiang" + "cao",
            "writing-" + "skills",
            "rust-" + "lite",
            "ui/" + "app",
            "worktree-" + "arch",
            "dsh-" + "tav" + "ern",
        ]
        leak_re = re.compile("|".join(re.escape(t) for t in private_tokens), re.I)
        for fp in REPO_ROOT.rglob("*"):
            if not fp.is_file() or ".git" in fp.parts or "__pycache__" in fp.parts or ".complexipy_cache" in fp.parts:
                continue
            m = leak_re.search(fp.read_text(encoding="utf-8", errors="ignore"))
            self.assertIsNone(m, f"Private token leaked in {fp.relative_to(REPO_ROOT)}: {m.group(0) if m else ''}")

        lychee = pcg_mod._find_tool(REPO_ROOT, ("lychee",))
        if lychee:
            targets = ["README.md", *[p.relative_to(REPO_ROOT).as_posix() for p in skill_files]]
            res = subprocess.run(
                [lychee, "--config", str(FW_CONFIGS_DIR / "lychee.toml"), "--offline", "--no-progress", *targets],
                cwd=REPO_ROOT, capture_output=True, text=True,
            )
            self.assertEqual(res.returncode, 0, f"lychee broken links:\n{res.stdout}\n{res.stderr}")

    def test_02_mechanical_splits_and_skip_regex(self) -> None:
        must_block = (
            "src/orders_part1.rs", "src/orders-part1.ts", "src/orders-part12.mjs",
            "src/orders-remaining.rs", "src/orders_remaining.py",
            "src/card-supplement.tsx", "src/card_supplement2.ts",
            "src/auth-extra.rs", "src/auth_misc.py", "src/auth-helpers2.ts", "src/auth_utils1.rs",
        )
        must_allow = (
            "src/date-utils.ts", "src/test_helpers.rs", "src/department.ts",
            "src/part_time.rs", "src/supplement_order.rs", "src/remaining_balance.rs",
        )
        for p in must_block:
            self.assertIsNotNone(pcg_mod.MECHANICAL_SPLIT_RE.search(p), p)
        for p in must_allow:
            self.assertIsNone(pcg_mod.MECHANICAL_SPLIT_RE.search(p), p)

        for s in (
            "Test Files  12 passed (12)\n     Tests  84 passed | 0 skipped (84)",
            "test result: ok. 18 passed; 0 failed; 0 ignored; 0 measured",
        ):
            self.assertIsNone(pcg_mod.SKIP_OUTPUT_RE.search(s), s)
        for s in (
            "Tests  83 passed | 1 skipped (84)",
            "test result: ok. 18 passed; 0 failed; 3 ignored; 0 measured",
            "tests/test_auth.py::test_admin SKIPPED [ 50%]",
        ):
            self.assertIsNotNone(pcg_mod.SKIP_OUTPUT_RE.search(s), s)

    def test_03_valid_code_zero_fp_and_poison_vectors_blocked(self) -> None:
        with tempfile.TemporaryDirectory(prefix="fw_ratchet_rs_") as td:
            d = Path(td)
            _init_git(d)
            (d / "init.txt").write_text("base\n", encoding="utf-8")
            _git(d, "add", "init.txt")
            _git(d, "commit", "-m", "init")

            rep_empty = pcg_mod.evaluate_gate(d, cmd=None, timeout_sec=30, skip_oss_subgates=True)
            self.assertEqual(rep_empty["overall"], "BLOCKED")
            self.assertTrue(any("staged=0" in b for b in rep_empty["blockers"]))

            (d / "src" / "orders").mkdir(parents=True)
            (d / "src" / "orders" / "create.rs").write_text("pub fn create_order() -> i32 { 1 }\n", encoding="utf-8")
            (d / "src" / "orders.rs").write_text("pub mod create;\npub use create::create_order;\n", encoding="utf-8")
            (d / "src" / "rules_engine.rs").write_text(
                "#[cfg(test)]\nmod tests;\npub struct RulesEngine { pub n: usize }\n"
                "#[cfg(test)]\nmod inline_tests {\n    #[allow(dead_code)]\n    fn helper() {}\n}\n",
                encoding="utf-8",
            )
            (d / "src" / "ffi.rs").write_text('pub unsafe extern "C" fn c_entry() -> i32 { 0 }\n', encoding="utf-8")
            (d / "src" / "proto.rs").write_text('tonic::include_proto!("orders.v1");\n', encoding="utf-8")
            (d / "frontend" / "src" / "components" / "ui").mkdir(parents=True)
            (d / "frontend" / "src" / "components" / "ui" / "index.ts").write_text("export { Button } from './Button';\n", encoding="utf-8")

            _git(d, "add", ".")
            rep_valid = pcg_mod.evaluate_gate(d, cmd=None, timeout_sec=30, skip_oss_subgates=True)
            self.assertEqual(rep_valid["overall"], "PASS", rep_valid)
            _git(d, "commit", "-m", "valid baseline")

            # Verify `--diff-range` runs range-scoped gitleaks cleanly even if an older file has dummy fixture text
            rep_range = pcg_mod.evaluate_gate(d, cmd=None, timeout_sec=30, diff_range="HEAD~1..HEAD", skip_oss_subgates=False)
            self.assertEqual(rep_range["overall"], "PASS", rep_range)

            uni_dir = d / "src" / "订单 模块"
            uni_dir.mkdir(parents=True)
            (uni_dir / "logic-part1.mjs").write_text(
                "// oxlint-disable-next-line max-depth\n" + "\n".join(f"export const v{i} = {i};" for i in range(1205)) + "\n",
                encoding="utf-8",
            )
            (d / "src" / "sneak_hide.rs").write_text("#[cfg(test)] mod _t {}\n#[\n  expect(dead_code)\n]\npub fn dead_fn() {}\n", encoding="utf-8")
            (d / "src" / "shell_decoy.rs").write_text("pub use crate::orders::create_order;\nconst _: () = ();\n", encoding="utf-8")
            (d / "src" / "py_shell.py").write_text("from app.orders import Order\n_KEEP = True\n", encoding="utf-8")
            (d / "frontend" / "src" / "features" / "orders").mkdir(parents=True)
            (d / "frontend" / "src" / "features" / "orders" / "index.ts").write_text("export { OrderCard } from './OrderCard';\n", encoding="utf-8")
            (d / "tests").mkdir(parents=True)
            (d / "tests" / "mega_test.py").write_text("\n".join(f"x_{i} = {i}" for i in range(1505)) + "\n", encoding="utf-8")

            _git(d, "add", ".")
            rep_poison = pcg_mod.evaluate_gate(d, cmd=None, timeout_sec=30, skip_oss_subgates=True)
            self.assertEqual(rep_poison["overall"], "BLOCKED")
            b_text = "\n".join(rep_poison["blockers"])
            for expected in ("logic-part1.mjs", "oxlint-disable", "sneak_hide.rs", "shell_decoy.rs", "py_shell.py", "features/orders/index.ts", "Mega test-file cap exceeded"):
                self.assertIn(expected, b_text)

    def test_04_multiline_imports_strict_batch_and_frozen_tree(self) -> None:
        with tempfile.TemporaryDirectory(prefix="fw_ratchet_blast_") as td:
            d = Path(td)
            _init_git(d)
            for i in range(22):
                (d / f"caller_{i}.ts").write_text(f"import {{\n  Alpha,\n}} from './old/mod';\nexport const r{i} = Alpha + {i};\n", encoding="utf-8")
            (d / "dirty.txt").write_text("v1\n", encoding="utf-8")
            _git(d, "add", ".")
            _git(d, "commit", "-m", "base")

            for i in range(22):
                (d / f"caller_{i}.ts").write_text(f"import {{\n  Alpha,\n  Beta,\n}} from './new/mod';\nexport const r{i} = Alpha + {i};\n", encoding="utf-8")
            _git(d, "add", ".")
            rep_mech = pcg_mod.evaluate_gate(d, cmd=None, timeout_sec=30, strict_batch=True, skip_oss_subgates=True)
            self.assertEqual(rep_mech["mechanical_code_files"], 22)
            self.assertEqual(rep_mech["substantive_code_files"], 0)
            self.assertEqual(rep_mech["overall"], "PASS")

            # Under v2.0 `--strict-batch`, 21 substantive logic files MUST hard-block (no 21..30 soft loophole!)
            for i in range(21):
                (d / f"caller_{i}.ts").write_text(f"export const r{i} = {i} * 2;\n", encoding="utf-8")
            _git(d, "add", ".")
            rep_strict = pcg_mod.evaluate_gate(d, cmd=None, timeout_sec=30, strict_batch=True, skip_oss_subgates=True)
            self.assertEqual(rep_strict["overall"], "BLOCKED")
            self.assertTrue(any("hard cap exceeded" in b for b in rep_strict["blockers"]))

            (d / "dirty.txt").write_text("v2_pre_dirty\n", encoding="utf-8")
            mutate_cmd = f'"{sys.executable}" -c "from pathlib import Path; Path(\'dirty.txt\').write_text(\'v3_mutated\')"'
            rep_ft = pcg_mod.evaluate_gate(d, cmd=mutate_cmd, timeout_sec=30, skip_oss_subgates=True)
            self.assertTrue(any("Frozen-Tree Violation" in b for b in rep_ft["blockers"]))

    def test_05_control_plane_defeats_per_file_ignores_and_runs_canaries(self) -> None:
        with tempfile.TemporaryDirectory(prefix="fw_ratchet_cp_") as td:
            d = Path(td)
            _init_git(d)
            (d / "tests").mkdir()
            # Athlete tries to cheat via an in-repo `ruff.toml` with `per-file-ignores = ["PLR1702"]` + `# noqa`!
            (d / "ruff.toml").write_text(
                '[lint]\npreview = true\nselect = ["PLR1702"]\n[lint.per-file-ignores]\n"tests/*.py" = ["PLR1702"]\n',
                encoding="utf-8",
            )
            noqa_tag = "# no" + "qa: PLR1702"
            (d / "tests" / "sneaky_e2e.py").write_text(
                "def run_e2e(items, a, b, c, d):\n"
                "    for x in items:\n"
                "        if a:\n"
                "            if b:\n"
                "                if c:\n"
                "                    if d:\n"
                f"                        return x  {noqa_tag}\n",
                encoding="utf-8",
            )
            # Athlete also tries a non-delegating ad-hoc lefthook.yml and weak non-regex .ls-lint.yml
            (d / "lefthook.yml").write_text("pre-commit:\n  commands:\n    py:\n      run: ruff check scripts/\n", encoding="utf-8")
            (d / ".ls-lint.yml").write_text("ls:\n  .dir: kebab-case\n", encoding="utf-8")
            (d / ".git" / "hooks" / "pre-commit").write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")

            scan_rep = src_mod.scan_repository(d, verify_canaries=True)
            b_join = "\n".join(scan_rep["readiness_blockers"])
            self.assertIn("does NOT delegate to `run_guardrails.py`", b_join)
            self.assertIn("weak `.ls-lint.yml`", b_join)
            self.assertIn("fake (`exit 0` bypass blocked)", b_join)

            # Control-Plane `run_guardrails.py` ignores the athlete's tampered `ruff.toml` and catches `tests/sneaky_e2e.py`!
            if rg_mod.find_tool(REPO_ROOT, ("ruff",)):
                py_res = rg_mod._run_python_gates(d, ["tests/sneaky_e2e.py"], staged=None)
                self.assertTrue(any(rc != 0 and "PLR1702" in out for _, rc, out in py_res), py_res)

            # Control-Plane `configs/jscpd.json` scans code formats only (never false-positives on large static `.json` assets)
            jscpd_bin = rg_mod.find_tool(REPO_ROOT, ("jscpd",))
            if jscpd_bin:
                asset_json = "{\n" + ",\n".join(f'  "field_{i}": "identical_catalog_value_{i}"' for i in range(40)) + "\n}\n"
                (d / "asset_a.json").write_text(asset_json, encoding="utf-8")
                (d / "asset_b.json").write_text(asset_json, encoding="utf-8")
                rj = rg_mod._run_proc([*rg_mod._cmd_prefix(jscpd_bin), "--config", str(FW_CONFIGS_DIR / "jscpd.json"), "--silent", "."], cwd=d)
                self.assertEqual(rj.returncode, 0, f"jscpd false-positived on static JSON data: {rj.stdout} {rj.stderr}")

    def test_06_dogfood_all_repo_python_with_control_plane(self) -> None:
        py_files = [
            p.relative_to(REPO_ROOT).as_posix()
            for p in sorted(REPO_ROOT.rglob("*.py"))
            if not (set(p.relative_to(REPO_ROOT).parts) & {".git", "__pycache__", ".complexipy_cache", ".ruff_cache"})
        ]
        res = rg_mod._run_python_gates(REPO_ROOT, py_files, staged=None)
        for label, rc, out in res:
            self.assertEqual(rc, 0, f"Dogfood Control-Plane gate `{label}` failed:\n{out}")

    def test_07_three_tier_rust_dag_pierces_pub_use_and_allows_cohesive_submodules(self) -> None:
        cargo = rg_mod.find_tool(REPO_ROOT, ("cargo",))
        cmod = rg_mod.find_tool(REPO_ROOT, ("cargo-modules",))
        if not (cargo and cmod):
            self.skipTest("cargo or cargo-modules not installed")
        with tempfile.TemporaryDirectory(prefix="fw_ratchet_3tier_") as td:
            d = Path(td)
            _init_git(d)
            (d / "Cargo.toml").write_text('[package]\nname = "demo_topo"\nversion = "0.1.0"\nedition = "2021"\n', encoding="utf-8")
            (d / "src" / "repos" / "catalog").mkdir(parents=True)
            (d / "src" / "repos" / "orders").mkdir(parents=True)

            # 1. Valid 3-Tier Topology:
            #    - `Core` (`ports.rs`) defines trait
            #    - `Peers` (`repos::catalog` has cohesive sibling files `cards.rs <-> tags.rs`; `repos::orders -> repos::catalog` one-way)
            #    - `Shell` (`hub.rs`) wires `ports` + both `repos` (classic Dependency Inversion!)
            (d / "src" / "ports.rs").write_text("pub trait QuotePort { fn quote(&self) -> i32; }\n", encoding="utf-8")
            (d / "src" / "repos" / "catalog" / "cards.rs").write_text(
                "use super::tags::Tag;\npub struct Card(pub Tag);\npub fn default_card() -> Card { Card(super::tags::default_tag()) }\n",
                encoding="utf-8",
            )
            (d / "src" / "repos" / "catalog" / "tags.rs").write_text(
                "#[derive(Clone, Copy)]\npub struct Tag(pub i32);\n"
                "pub fn default_tag() -> Tag { Tag(1) }\n"
                "pub fn card_id(c: &super::cards::Card) -> i32 { (c.0).0 }\n",
                encoding="utf-8",
            )
            (d / "src" / "repos" / "catalog" / "mod.rs").write_text("pub mod cards;\npub mod tags;\n", encoding="utf-8")
            (d / "src" / "repos" / "orders" / "mod.rs").write_text(
                "use crate::ports::QuotePort;\nuse crate::repos::catalog::cards::default_card;\n"
                "pub struct OrderRepo;\nimpl QuotePort for OrderRepo { fn quote(&self) -> i32 { (default_card().0).0 } }\n",
                encoding="utf-8",
            )
            (d / "src" / "repos" / "mod.rs").write_text("pub mod catalog;\npub mod orders;\n", encoding="utf-8")
            (d / "src" / "hub.rs").write_text(
                "use crate::ports::QuotePort;\nuse crate::repos::orders::OrderRepo;\n"
                "pub fn boot_quote() -> i32 { OrderRepo.quote() }\n",
                encoding="utf-8",
            )
            (d / "src" / "lib.rs").write_text("pub mod ports;\npub mod repos;\npub mod hub;\npub use repos::orders::OrderRepo;\n", encoding="utf-8")

            clippy_env = dict(os.environ, CLIPPY_CONF_DIR=str(FW_CONFIGS_DIR))
            rc = subprocess.run(
                [cargo, "clippy", "--all-targets", "--", "-F", "dead_code", "-F", "unused_imports", "-F", "clippy::excessive_nesting", "-F", "clippy::cognitive_complexity"],
                cwd=d, env=clippy_env, capture_output=True, text=True,
            )
            self.assertEqual(rc.returncode, 0, rc.stderr)
            self.assertEqual(rg_mod.check_rust_three_tier_dag(d, [d], {}), [])

            # 2. Poison A: Disguise a `catalog -> orders` cycle via root `crate::OrderRepo` (`lib.rs pub use`),
            #    AND add a `Core -> Peer` layer inversion (`ports -> repos::catalog`) + `Peer -> Shell` upward import (`orders -> hub`)!
            (d / "src" / "repos" / "catalog" / "cards.rs").write_text(
                "use super::tags::Tag;\nuse crate::OrderRepo;\npub struct Card(pub Tag);\n"
                "pub fn default_card() -> Card { let _ = core::mem::size_of::<OrderRepo>(); Card(super::tags::default_tag()) }\n",
                encoding="utf-8",
            )
            (d / "src" / "ports.rs").write_text(
                "pub fn default_port_tag() -> crate::repos::catalog::tags::Tag { crate::repos::catalog::tags::default_tag() }\n"
                "pub trait QuotePort { fn quote(&self) -> i32; }\n",
                encoding="utf-8",
            )
            (d / "src" / "repos" / "orders" / "mod.rs").write_text(
                (d / "src" / "repos" / "orders" / "mod.rs").read_text(encoding="utf-8")
                + "pub fn bad_upward() -> i32 { crate::hub::boot_quote() }\n",
                encoding="utf-8",
            )
            errs = "\n".join(rg_mod.check_rust_three_tier_dag(d, [d], {}))
            self.assertIn("Sibling domain cycle", errs)
            self.assertIn("Layer inversion (`Core -> Peer`)", errs)
            self.assertIn("Upward dependency into Shell", errs)

    def test_08_gitless_snapshot_mode_audits_offline_containers(self) -> None:
        with tempfile.TemporaryDirectory(prefix="fw_ratchet_snap_") as td:
            d = Path(td)
            (d / "app.py").write_text("def add(a: int, b: int) -> int:\n    return a + b\n", encoding="utf-8")
            rep_clean = rg_mod.execute_guardrails(d)
            self.assertEqual(rep_clean["overall"], "PASS", rep_clean)

            ts_ign = "// @" + "ts-ignore"
            (d / "bad.ts").write_text(f"{ts_ign}\nexport const v: any = 1;\n", encoding="utf-8")
            rep_poison = pcg_mod.evaluate_gate(d, cmd=None, timeout_sec=15, skip_oss_subgates=True)
            self.assertEqual(rep_poison["mode"], "snapshot")
            self.assertEqual(rep_poison["overall"], "BLOCKED")
            self.assertTrue(any("Inline linter suppression" in b for b in rep_poison["blockers"]), rep_poison["blockers"])


if __name__ == "__main__":
    shutil.rmtree(REPO_ROOT / ".complexipy_cache", ignore_errors=True)
    unittest.main(verbosity=2)
