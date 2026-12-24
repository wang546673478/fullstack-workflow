#!/usr/bin/env python3
"""Permanent anti-regression & red-team poison test ratchet for fullstack-workflow.

Run directly (`python tests/test_guardrails_and_skills.py`) or via `pytest`.
Covers:
1. All 10 `SKILL.md` progressive-disclosure budgets (30..70 lines, no stuffed mega-lines),
   zero private project/path leaks across tracked files, and offline `lychee` link integrity.
2. `MECHANICAL_SPLIT_RE` (`*[-_]partN`, `*[-_]remaining`, `*[-_]supplement`, `*[-_]extra`)
   and `SKIP_OUTPUT_RE` (`0 skipped` never false-positives; non-zero `skipped`/`ignored`/`todo` blocked).
3. Rust `#[cfg(test)] mod tests;` top-of-file safety, brace-accurate inline test stripping,
   modern `foo.rs` + `foo/` parent module entrypoints, FFI/macro files, multi-line `#[expect]`/`#[allow]`
   blocks, UTF-8 + spaced paths, `.mjs` coverage, forwarding-shell decoys (`const _: () = ()`, `const _keep = 1`),
   extension-scoped `locales/` god-file blocks, `staged=0` block, and `--diff-range` Pro-Grader mode.
4. Multi-line `import { ... }` / `use { ... }` caller-sync exemption vs. semicolon-chained code,
   20/30 substantive batch tiers, and SHA-256 Frozen-Tree mutation detection on pre-dirty files.
5. `scan_repo_context.py --verify-ready` config content-fingerprint anti-hollowing (0-byte shells,
   missing `preview = true` on Ruff `PLR1702`, fake `exit 0` hooks), static-asset truncation immunity,
   and standalone-script `tach` exemption.
6. Live CLI integration tests against `ruff` (`PLR1702` + `preview = true`), `complexipy` (dogfooding
   the suite's own Python scripts at `<= 20`), and `cargo clippy` (`excessive-nesting-threshold = 6`)
   + `cargo-modules` DOT module-only cycle detection (when `ruff`/`complexipy`/`cargo` are installed).
"""
from __future__ import annotations

import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SCAN_SCRIPT = REPO_ROOT / "skills" / "fullstack-workflow" / "scripts" / "scan_repo_context.py"
GATE_SCRIPT = REPO_ROOT / "skills" / "git-workflow" / "scripts" / "pre_commit_gate.py"

for _p in (str(SCAN_SCRIPT.parent), str(GATE_SCRIPT.parent)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import pre_commit_gate as pcg_mod  # noqa: E402
import scan_repo_context as src_mod  # noqa: E402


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

        # Assemble private terms dynamically so this test file itself stays 100% generic
        private_tokens = [
            "tav" + "ern",
            "xiang" + "cao",
            "writing-" + "skills",
            "rust-" + "lite",
            "ui/" + "app",
            "worktree-" + "arch",
            "dsh-" + "tavern",
        ]
        leak_re = re.compile("|".join(re.escape(t) for t in private_tokens), re.I)
        tracked_out = _git(REPO_ROOT, "ls-files").stdout.splitlines()
        files_to_scan = [REPO_ROOT / r for r in tracked_out] if tracked_out else list(REPO_ROOT.rglob("*"))
        for fp in files_to_scan:
            if not fp.is_file() or ".git" in fp.parts or "__pycache__" in fp.parts:
                continue
            m = leak_re.search(fp.read_text(encoding="utf-8", errors="ignore"))
            self.assertIsNone(m, f"Private token leaked in {fp.relative_to(REPO_ROOT)}: {m.group(0) if m else ''}")

        lychee = pcg_mod._find_tool(REPO_ROOT, ("lychee",))
        if lychee:
            targets = ["README.md", *[p.relative_to(REPO_ROOT).as_posix() for p in skill_files]]
            res = subprocess.run([lychee, "--offline", "--no-progress", "--include-fragments", *targets], cwd=REPO_ROOT, capture_output=True, text=True)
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

        green_outputs = (
            "Test Files  12 passed (12)\n     Tests  84 passed | 0 skipped (84)",
            "============================== 42 passed, 0 skipped in 1.12s ==============================",
            "test result: ok. 18 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out",
            "2026-12-24 INFO cache: skipped warmup for 0 stale entries",
        )
        skip_outputs = (
            "Tests  83 passed | 1 skipped (84)",
            "Tests  80 passed | 2 todo (82)",
            "41 passed, 1 skipped in 0.88s",
            "tests/test_auth.py::test_admin SKIPPED [ 50%]",
            "test result: ok. 18 passed; 0 failed; 3 ignored; 0 measured",
            "test wallet::tests::slow_case ... ignored",
        )
        for s in green_outputs:
            self.assertIsNone(pcg_mod.SKIP_OUTPUT_RE.search(s), s)
        for s in skip_outputs:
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
                "use std::collections::HashMap;\n\n#[cfg(test)]\nmod tests;\n\n"
                "pub struct RulesEngine {\n    pub items: HashMap<String, i32>,\n}\n\n"
                "impl RulesEngine {\n    pub fn count(&self) -> usize { self.items.len() }\n}\n\n"
                "#[cfg(test)]\n#[allow(clippy::unwrap_used)]\nmod inline_tests {\n"
                "    #[allow(dead_code)]\n    fn helper() {}\n}\n",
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

            rep_range = pcg_mod.evaluate_gate(d, cmd=None, timeout_sec=30, diff_range="HEAD~1..HEAD", skip_oss_subgates=True)
            self.assertEqual(rep_range["overall"], "PASS")
            self.assertEqual(rep_range["target_count"], 6)

            uni_dir = d / "src" / "订单 模块"
            uni_dir.mkdir(parents=True)
            (uni_dir / "logic-part1.mjs").write_text(
                "// oxlint-disable-next-line max-depth\n" + "\n".join(f"export const v{i} = {i};" for i in range(1205)) + "\n",
                encoding="utf-8",
            )
            (d / "src" / "sneak_hide.rs").write_text(
                "#[cfg(test)] mod _t {}\n#[\n  expect(\n    dead_code\n  )\n]\npub fn dead_fn() {}\n",
                encoding="utf-8",
            )
            (d / "src" / "shell_decoy.rs").write_text(
                "pub use crate::orders::create_order;\nconst _: () = ();\n#[cfg(test)]\n#[test]\nfn t() {}\n",
                encoding="utf-8",
            )
            (d / "src" / "py_shell.py").write_text(
                '"""Forwarding shim."""\nfrom app.orders import (\n    Order,\n    create_order,\n)\n__all__ = ["Order"]\n_KEEP = True\n',
                encoding="utf-8",
            )
            (d / "frontend" / "src" / "features" / "orders").mkdir(parents=True)
            (d / "frontend" / "src" / "features" / "orders" / "index.ts").write_text(
                "const _keep = 1;\nexport { OrderCard } from './OrderCard';\n",
                encoding="utf-8",
            )
            (d / "frontend" / "src" / "locales").mkdir(parents=True)
            (d / "frontend" / "src" / "locales" / "sneaky.tsx").write_text(
                "\n".join(f"export const c{i} = {i};" for i in range(1210)) + "\n",
                encoding="utf-8",
            )

            _git(d, "add", ".")
            rep_poison = pcg_mod.evaluate_gate(d, cmd=None, timeout_sec=30, skip_oss_subgates=True)
            self.assertEqual(rep_poison["overall"], "BLOCKED")
            b_text = "\n".join(rep_poison["blockers"])
            for expected in (
                "Mechanical split filename", "logic-part1.mjs", "oxlint-disable",
                "sneak_hide.rs", "shell_decoy.rs", "py_shell.py",
                "features/orders/index.ts", "locales/sneaky.tsx",
            ):
                self.assertIn(expected, b_text)

    def test_04_multiline_imports_batch_tiers_and_frozen_tree(self) -> None:
        with tempfile.TemporaryDirectory(prefix="fw_ratchet_blast_") as td:
            d = Path(td)
            _init_git(d)
            for i in range(25):
                (d / f"caller_{i}.ts").write_text(
                    f"import {{\n  Alpha,\n  Beta,\n}} from './old/mod';\nexport const run{i} = () => Alpha + Beta + {i};\n",
                    encoding="utf-8",
                )
                (d / f"rcaller_{i}.rs").write_text(
                    f"use crate::old_mod::{{\n    Alpha,\n    Beta,\n}};\npub fn r{i}() -> i32 {{ {i} }}\n",
                    encoding="utf-8",
                )
            (d / "sneaky.py").write_text("import os\ndef ok() -> int:\n    return 1\n", encoding="utf-8")
            (d / "dirty.txt").write_text("v1\n", encoding="utf-8")
            _git(d, "add", ".")
            _git(d, "commit", "-m", "base")

            for i in range(25):
                (d / f"caller_{i}.ts").write_text(
                    f"import {{\n  Alpha,\n  Beta,\n  Gamma,\n}} from './new_domain/mod';\nexport const run{i} = () => Alpha + Beta + {i};\n",
                    encoding="utf-8",
                )
                (d / f"rcaller_{i}.rs").write_text(
                    f"use crate::new_domain::mod_a::{{\n    Alpha,\n    Beta,\n}};\npub fn r{i}() -> i32 {{ {i} }}\n",
                    encoding="utf-8",
                )
            (d / "sneaky.py").write_text("import os; os.getenv('X')\ndef ok() -> int:\n    return 1\n", encoding="utf-8")
            _git(d, "add", ".")
            rep = pcg_mod.evaluate_gate(d, cmd=None, timeout_sec=30, skip_oss_subgates=True)
            self.assertEqual(rep["mechanical_code_files"], 50)
            self.assertEqual(rep["substantive_code_files"], 1)
            self.assertEqual(rep["overall"], "PASS")

            (d / "dirty.txt").write_text("v2_pre_dirty\n", encoding="utf-8")
            mutate_cmd = f'"{sys.executable}" -c "from pathlib import Path; Path(\'dirty.txt\').write_text(\'v3_mutated\')"'
            rep_ft = pcg_mod.evaluate_gate(d, cmd=mutate_cmd, timeout_sec=30, skip_oss_subgates=True)
            self.assertTrue(any("Frozen-Tree Violation" in b for b in rep_ft["blockers"]))

    def test_05_scan_repo_context_anti_hollowing_and_asset_priority(self) -> None:
        with tempfile.TemporaryDirectory(prefix="fw_ratchet_scan_") as td:
            d = Path(td)
            _init_git(d)
            (d / "assets").mkdir()
            for i in range(80):
                (d / "assets" / f"img_{i:03d}.png").write_bytes(b"PNG")
            (d / "scripts").mkdir()
            for i in range(6):
                (d / "scripts" / f"job_{i}.py").write_text("def main():\n    return 1\n", encoding="utf-8")
            (d / "src").mkdir()
            (d / "package.json").write_text('{"name":"app"}', encoding="utf-8")
            (d / "src" / "app.ts").write_text("export const x = 1;\n", encoding="utf-8")
            for hollow in ("lefthook.yml", ".ls-lint.yml", ".jscpd.json", "sgconfig.yml", "biome.json", ".oxlintrc.json", "knip.json", ".dependency-cruiser.cjs"):
                (d / hollow).write_text("", encoding="utf-8")
            (d / "ruff.toml").write_text('[lint]\nselect = ["PLR1702"]\n', encoding="utf-8")
            (d / ".git" / "hooks" / "pre-commit").write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")

            rep = src_mod.scan_repository(d, max_files=25)
            self.assertIn("Node/JS/TS", rep["detected_stacks"])
            self.assertIn("Python", rep["detected_stacks"])
            self.assertFalse(rep["python_package_dag_required"])
            b_join = "\n".join(rep["readiness_blockers"])
            for expected in ("Invalid/hollow `biome.json`", "Invalid/hollow `ruff.toml`", "fake `exit 0` hook blocked"):
                self.assertIn(expected, b_join)

    def test_06_dogfood_own_scripts_with_ruff_and_complexipy(self) -> None:
        py_files = sorted({
            str(SCAN_SCRIPT),
            str(GATE_SCRIPT),
            *[str(p) for p in (REPO_ROOT / "skills" / "fullstack-workflow" / "scripts").glob("*.py")],
        })
        ruff = pcg_mod._find_tool(REPO_ROOT, ("ruff",))
        if ruff:
            r = subprocess.run(
                [ruff, "check", "--preview", "--ignore-noqa", "--select", "E,F,PLR1702,RUF100", "--ignore", "E501", *py_files],
                cwd=REPO_ROOT, capture_output=True, text=True,
            )
            self.assertEqual(r.returncode, 0, f"Ruff failed on skill scripts:\n{r.stdout}\n{r.stderr}")

        cpx = pcg_mod._find_tool(REPO_ROOT, ("complexipy",))
        if cpx:
            with tempfile.TemporaryDirectory(prefix="fw_cpx_") as td:
                r = subprocess.run([cpx, "--max-complexity-allowed", "20", *py_files], cwd=td, capture_output=True, text=True)
                self.assertEqual(r.returncode, 0, f"Complexipy > 20 on skill scripts:\n{r.stdout}\n{r.stderr}")

    def test_07_live_rust_clippy_calibration_and_cargo_modules_dag(self) -> None:
        cargo = pcg_mod._find_tool(REPO_ROOT, ("cargo",))
        cmod = pcg_mod._find_tool(REPO_ROOT, ("cargo-modules",))
        if not (cargo and cmod):
            self.skipTest("cargo or cargo-modules not installed")
        with tempfile.TemporaryDirectory(prefix="fw_ratchet_cargo_") as td:
            d = Path(td)
            _init_git(d)
            (d / "clippy.toml").write_text("excessive-nesting-threshold = 6\ncognitive-complexity-threshold = 30\n", encoding="utf-8")
            (d / "Cargo.toml").write_text('[package]\nname = "demo_dag"\nversion = "0.1.0"\nedition = "2021"\n', encoding="utf-8")
            (d / "src").mkdir()
            (d / "src" / "orders.rs").write_text(
                "pub struct OrderSnapshot { pub raw: String }\n"
                "impl OrderSnapshot {\n"
                "    pub fn new(raw: String) -> Self { Self { raw } }\n"
                "    pub fn validate(&self, xs: &[i32], a: bool, b: bool) -> i32 {\n"
                "        let mut s = 0;\n"
                "        for &x in xs { if a { if b { if x > 0 { s += x; } } } }\n"
                "        s + self.raw.len() as i32\n"
                "    }\n"
                "}\n",
                encoding="utf-8",
            )
            (d / "src" / "billing.rs").write_text(
                "use crate::orders::OrderSnapshot;\npub fn bill(s: &OrderSnapshot) -> usize { s.raw.len() }\n",
                encoding="utf-8",
            )
            (d / "src" / "lib.rs").write_text("pub mod orders;\npub mod billing;\n", encoding="utf-8")

            rc = subprocess.run(
                [cargo, "clippy", "--all-targets", "--", "-F", "dead_code", "-F", "unused_imports", "-F", "clippy::excessive_nesting", "-F", "clippy::cognitive_complexity"],
                cwd=d, capture_output=True, text=True,
            )
            self.assertEqual(rc.returncode, 0, f"Clippy threshold=6 failed:\n{rc.stdout}\n{rc.stderr}")
            self.assertEqual(pcg_mod.check_rust_module_dag(d), [])

            (d / "src" / "billing.rs").write_text(
                "use crate::orders::OrderSnapshot;\npub struct Receipt(pub usize);\n"
                "pub fn bill(s: &OrderSnapshot) -> Receipt { Receipt(s.raw.len()) }\n",
                encoding="utf-8",
            )
            (d / "src" / "orders.rs").write_text(
                "use crate::billing::Receipt;\n"
                + (d / "src" / "orders.rs").read_text(encoding="utf-8")
                + "\npub fn ping(r: &Receipt) -> usize { r.0 }\n",
                encoding="utf-8",
            )
            cyc = pcg_mod.check_rust_module_dag(d)
            self.assertTrue(any("Rust module dependency cycle" in b for b in cyc), cyc)


if __name__ == "__main__":
    shutil.rmtree(REPO_ROOT / ".complexipy_cache", ignore_errors=True)
    unittest.main(verbosity=2)
