#!/usr/bin/env python3
"""Immutable Control-Plane Guardrail Engine, 3-Tier Topology DAG & Live Canary Verifier (v2.0).

First-Principles Architecture:
1. Control-Plane / Data-Plane Separation: Enforces OSS linters using immutable baseline configs
   stored inside this skill (`configs/*` + `CLIPPY_CONF_DIR`) across ALL repository files (immune to
   in-repo `per-file-ignores`, `warn` downgrades, narrowed directory globs, or 0-byte hollow configs).
2. Live Canary Self-Verification (`--canary`): Proves by real execution in an isolated temp dir that
   the active local OSS toolchain (`depcruise` under TS 5/6/7 + SWC, `ruff PLR1702`, `biome`, `oxlint`)
   genuinely exits `1` on poisoned code before trusting green checks.
3. Compiler-Semantic 3-Tier Topology DAG (`Core -> Peers -> Shell`):
   - `Core` (`db`, `crypto`, `ports`, `error`, `infra`, `http`, `shared`, `services`) MUST NOT depend on `Peers` or `Shell`.
   - `Peers` (`modules/*`, `repos/*`, `features/*`, or top-level domain modules) MUST form a strict DAG
     across sibling domains (seeing straight through `lib.rs` `pub use` re-export disguises!), while
     allowing cohesive intra-domain submodule organization without false positives.
   - `Shell` (`app`, `hub`, `main`) may wire all `Core` and `Peers`, and MUST NEVER be imported upward.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

SKILL_DIR = Path(__file__).resolve().parent.parent
CONFIGS_DIR = SKILL_DIR / "configs"
GATE_SCRIPT = SKILL_DIR.parent / "git-workflow" / "scripts" / "pre_commit_gate.py"

PRUNE_DIRS = {
    ".git", ".hg", ".svn", "node_modules", ".next", ".nuxt", "dist", "build",
    "out", "target", ".venv", "venv", "env", "__pycache__", ".pytest_cache",
    ".mypy_cache", ".ruff_cache", ".complexipy_cache", ".jscpd", ".turbo",
    ".cache", "coverage", "vendor", "third_party",
}
JS_TS_EXTS = {".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".mts", ".cts"}
DEFAULT_RUST_SHELL_SEGMENTS = {"app", "hub", "bin"}
DEFAULT_RUST_CORE_SEGMENTS = {
    "db", "crypto", "ports", "error", "errors", "permissions", "timestamps",
    "http", "infra", "config", "middleware", "shared", "types",
}
DEFAULT_RUST_PEER_CONTAINERS = {"modules", "repos", "features", "domains"}


def _discover_node_bins(root: Path) -> list[Path]:
    bins: list[Path] = []
    for pat in ("package.json", "*/package.json", "*/*/package.json"):
        for pkg in sorted(root.glob(pat)):
            bdir = pkg.parent / "node_modules" / ".bin"
            if bdir.is_dir() and bdir not in bins:
                bins.append(bdir)
    return bins


def find_tool(root: Path, names: tuple[str, ...]) -> str | None:
    for n in names:
        hit = shutil.which(n)
        if hit:
            return hit
    winget = Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft" / "WinGet" / "Links" if os.name == "nt" else Path("/nonexistent")
    dirs = [Path.home() / ".cargo" / "bin", Path.home() / ".local" / "bin", winget, *_discover_node_bins(root)]
    exts = (".cmd", ".exe", "") if os.name == "nt" else ("",)
    for d in dirs:
        for n in names if d.is_dir() else ():
            cand = next((d / f"{n}{ext}" for ext in exts if (d / f"{n}{ext}").is_file()), None)
            if cand:
                return str(cand)
    return None


def _cmd_prefix(bin_path: str) -> list[str]:
    if os.name == "nt" and bin_path.lower().endswith(".cmd"):
        return ["cmd", "/c", bin_path]
    return [bin_path]


def _run_proc(cmd: list[str], cwd: Path, env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace")


def discover_workspace_targets(root: Path) -> dict[str, Any]:
    fe_apps: list[Path] = []
    cargo_roots: list[Path] = []
    py_files: list[str] = []

    for cur, dnames, fnames in os.walk(root, topdown=True, followlinks=False):
        dnames[:] = sorted(d for d in dnames if d not in PRUNE_DIRS)
        cp = Path(cur)
        if "package.json" in fnames and (cp / "src").is_dir():
            fe_apps.append(cp)
        if "Cargo.toml" in fnames:
            txt = (cp / "Cargo.toml").read_text(encoding="utf-8", errors="ignore")
            if "[workspace]" in txt or not any(anc in cargo_roots for anc in cp.parents):
                cargo_roots.append(cp)
        for fn in fnames:
            if fn.lower().endswith(".py"):
                py_files.append((cp / fn).relative_to(root).as_posix())

    top_cargo = [c for c in cargo_roots if not any(other != c and other in c.parents for other in cargo_roots)]
    return {"frontend_apps": fe_apps, "cargo_roots": top_cargo, "py_files": sorted(py_files)}


def _tarjan_scc(adj: dict[str, set[str]]) -> list[list[str]]:
    idx_box = [0]
    idx_map: dict[str, int] = {}
    low: dict[str, int] = {}
    stack: list[str] = []
    on_stack: set[str] = set()
    sccs: list[list[str]] = []

    def dfs(v: str) -> None:
        idx_map[v] = low[v] = idx_box[0]
        idx_box[0] += 1
        stack.append(v)
        on_stack.add(v)
        for w in sorted(adj.get(v, ())):
            if w not in idx_map:
                dfs(w)
                low[v] = min(low[v], low[w])
            elif w in on_stack:
                low[v] = min(low[v], idx_map[w])
        if low[v] != idx_map[v]:
            return
        comp: list[str] = []
        while True:
            w = stack.pop()
            on_stack.remove(w)
            comp.append(w)
            if w == v:
                break
        if len(comp) > 1:
            sccs.append(list(reversed(comp)))

    for node in sorted(adj):
        if node not in idx_map:
            dfs(node)
    return sccs


def _classify_rust_mod(mod_path: str, pkg_name: str, topo_ovr: dict[str, Any]) -> tuple[str, str]:
    if mod_path == pkg_name:
        return ("root", pkg_name)
    rel = mod_path[len(pkg_name) + 2 :] if mod_path.startswith(f"{pkg_name}::") else mod_path
    parts = rel.split("::")
    head = parts[0]
    shell_segs = set(topo_ovr.get("shell", DEFAULT_RUST_SHELL_SEGMENTS))
    core_segs = set(topo_ovr.get("core", DEFAULT_RUST_CORE_SEGMENTS))
    peer_containers = set(topo_ovr.get("peer_containers", DEFAULT_RUST_PEER_CONTAINERS))

    if head in shell_segs:
        return ("shell", head)
    if head in peer_containers:
        return ("peer", f"{head}::{parts[1]}" if len(parts) > 1 else head)
    if head in core_segs:
        return ("core", head)
    return ("peer", head)


def _enclosing_mod(item: str, mod_nodes: set[str]) -> str:
    parts = item.split("::")
    for k in range(len(parts), 0, -1):
        cand = "::".join(parts[:k])
        if cand in mod_nodes:
            return cand
    return "::".join(parts[:-1]) if len(parts) > 1 else parts[0]


def _infer_all_mod_nodes(dot_text: str, pkg_name: str) -> set[str]:
    mods = set(re.findall(r'^\s*"([^"]+)"\s*\[[^\]]*\];\s*//\s*"(?:mod|crate)"\s*node', dot_text, re.M)) | {pkg_name}
    for parent, child in re.findall(r'"([^"]+)"\s*->\s*"([^"]+)"\s*\[label="owns"', dot_text):
        if parent in mods:
            pass
    for node_path, kind in re.findall(r'^\s*"([^"]+)"\s*\[[^\]]*\];\s*//\s*"([^"]+)"\s*node', dot_text, re.M):
        if kind in ("mod", "crate"):
            parts = node_path.split("::")
            for k in range(1, len(parts) + 1):
                mods.add("::".join(parts[:k]))
    return mods


def _file_path_to_rust_mod(src_dir: Path, rs_file: Path, pkg_name: str) -> str:
    rel = rs_file.relative_to(src_dir).as_posix()
    if rel in ("lib.rs", "main.rs"):
        return pkg_name
    if rel.endswith("/mod.rs"):
        rel = rel[: -len("/mod.rs")]
    else:
        rel = rel[: -len(".rs")]
    return f"{pkg_name}::{rel.replace('/', '::')}"


def _extract_inline_qualified_edges(crate_dir: Path, pkg_name: str) -> list[tuple[str, str]]:
    src_dir = crate_dir / "src"
    if not src_dir.is_dir():
        return []
    re_exports: dict[str, str] = {}
    lib_rs = src_dir / "lib.rs"
    if lib_rs.is_file():
        lib_txt = lib_rs.read_text(encoding="utf-8", errors="ignore")
        for mod_prefix, sym in re.findall(r"pub\s+use\s+(?:crate::)?([a-zA-Z0-9_:]+)::([A-Za-z0-9_]+)\s*;", lib_txt):
            re_exports[sym] = f"{pkg_name}::{mod_prefix}"

    edges: list[tuple[str, str]] = []
    qual_re = re.compile(rf"\b(?:crate|{re.escape(pkg_name)})::([A-Za-z_]\w*(?:::[A-Za-z_]\w*)*)")
    for rs_p in sorted(src_dir.rglob("*.rs")):
        low_rel = rs_p.relative_to(src_dir).as_posix().lower()
        if "/tests/" in f"/{low_rel}" or low_rel.endswith(("_tests.rs", "/tests.rs")):
            continue
        raw = re.sub(r"(?m)//.*$", "", rs_p.read_text(encoding="utf-8", errors="ignore"))
        raw = re.sub(r"#\[\s*cfg\s*\(\s*test\s*\)\s*\][\s\S]*$", "", raw)
        src_mod = _file_path_to_rust_mod(src_dir, rs_p, pkg_name)
        for chain in qual_re.findall(raw):
            first = chain.split("::")[0]
            target = re_exports.get(first, f"{pkg_name}::{chain}")
            edges.append((src_mod, target))
    return edges


def _analyze_rust_crate_topology(dot_text: str, pkg_name: str, topo_ovr: dict[str, Any], crate_dir: Path | None = None) -> list[str]:
    mod_nodes = _infer_all_mod_nodes(dot_text, pkg_name)
    has_explicit_containers = any(
        m.startswith(f"{pkg_name}::{c}::")
        for m in mod_nodes
        for c in set(topo_ovr.get("peer_containers", DEFAULT_RUST_PEER_CONTAINERS))
    )
    eff_ovr = dict(topo_ovr)
    if not has_explicit_containers and "core" not in topo_ovr:
        eff_ovr["core"] = {"error", "errors", "types", "shared"}

    blockers: list[str] = []
    peer_adj: dict[str, set[str]] = {}
    peer_examples: dict[tuple[str, str], str] = {}
    seen_layer_err: set[tuple[str, str]] = set()
    all_raw_edges = re.findall(r'"([^"]+)"\s*->\s*"([^"]+)"\s*\[label="uses"', dot_text)
    if crate_dir is not None:
        all_raw_edges.extend(_extract_inline_qualified_edges(crate_dir, pkg_name))

    for raw_src, raw_dst in all_raw_edges:
        ms, md = _enclosing_mod(raw_src, mod_nodes), _enclosing_mod(raw_dst, mod_nodes)
        if ms == md or md.startswith(f"{ms}::") or ms.startswith(f"{md}::"):
            continue
        ts, gs = _classify_rust_mod(ms, pkg_name, eff_ovr)
        td, gd = _classify_rust_mod(md, pkg_name, eff_ovr)
        if ts == "root" or td == "root" or gs == gd:
            continue
        if td == "shell" and ts != "shell" and (gs, gd) not in seen_layer_err:
            seen_layer_err.add((gs, gd))
            blockers.append(f"[{pkg_name}] Upward dependency into Shell `{gd}`: `{ms} -> {md}` (`Peers`/`Core` must never import `Shell`).")
        elif ts == "core" and td == "peer" and (gs, gd) not in seen_layer_err:
            seen_layer_err.add((gs, gd))
            blockers.append(f"[{pkg_name}] Layer inversion (`Core -> Peer`): `{ms} -> {md}` (move shared types/errors into `Core`, never import `Peers` from `Core`).")
        elif ts == "peer" and td == "peer":
            peer_adj.setdefault(gs, set()).add(gd)
            peer_adj.setdefault(gd, set())
            peer_examples.setdefault((gs, gd), f"{ms} -> {md}")

    for scc in _tarjan_scc(peer_adj)[:5]:
        chain = " -> ".join([*scc, scc[0]])
        sample_edges = [peer_examples[(scc[i], scc[(i + 1) % len(scc)])] for i in range(len(scc)) if (scc[i], scc[(i + 1) % len(scc)]) in peer_examples]
        hint = f" (e.g. `{sample_edges[0]}`)" if sample_edges else ""
        blockers.append(f"[{pkg_name}] Sibling domain cycle (`Peers` must form a strict DAG): `{chain}`{hint}")
    return blockers


def check_rust_three_tier_dag(root: Path, cargo_roots: list[Path], topo_cfg: dict[str, Any]) -> list[str]:
    cargo = find_tool(root, ("cargo",))
    if not cargo or not find_tool(root, ("cargo-modules",)):
        return ["Missing `cargo-modules` CLI for compiler-semantic Rust 3-Tier DAG verification."]
    blockers: list[str] = []
    for ws_dir in cargo_roots:
        tomls = [p for p in sorted(ws_dir.rglob("Cargo.toml")) if not (set(p.relative_to(ws_dir).parts) & PRUNE_DIRS)]
        for ct in tomls:
            m = re.search(r'(?ms)^\[package\]\s+.*?^\s*name\s*=\s*"([^"]+)"', ct.read_text(encoding="utf-8", errors="ignore"))
            if not m or not (ct.parent / "src" / "lib.rs").is_file():
                continue
            pkg = m.group(1)
            res = _run_proc([cargo, "modules", "dependencies", "-p", pkg, "--lib", "--no-externs", "--no-sysroot"], cwd=ws_dir)
            if res.returncode != 0:
                tail = "\n".join((res.stdout + "\n" + res.stderr).strip().splitlines()[-6:])
                blockers.append(f"`cargo modules dependencies -p {pkg}` failed (`exit={res.returncode}`): {tail}")
                continue
            ovr = topo_cfg.get("rust_crates", {}).get(pkg, {})
            blockers.extend(_analyze_rust_crate_topology(res.stdout, pkg.replace("-", "_"), ovr, crate_dir=ct.parent))
    return blockers


def _probe_depcruise_canary(root: Path, fe_dir: Path) -> str | None:
    depcruise = find_tool(root, ("depcruise",))
    if not depcruise:
        return "Missing `depcruise` binary."
    nm = fe_dir / "node_modules"
    env = dict(os.environ, NODE_PATH=str(nm)) if nm.is_dir() else None
    with tempfile.TemporaryDirectory(prefix="fw_canary_dc_") as td:
        d = Path(td)
        (d / "src" / "features" / "a").mkdir(parents=True)
        (d / "src" / "features" / "b").mkdir(parents=True)
        (d / "src" / "features" / "a" / "x.ts").write_text("import { y } from '../b/y.ts';\nexport const x = () => y();\n", encoding="utf-8")
        (d / "src" / "features" / "b" / "y.ts").write_text("import { x } from '../a/x.ts';\nexport const y = () => x();\n", encoding="utf-8")
        res = _run_proc([*_cmd_prefix(depcruise), "--config", str(CONFIGS_DIR / "depcruise.cjs"), "src"], cwd=d, env=env)
        if res.returncode == 0:
            return "`depcruise` Canary Probe FAILED: poisoned circular/cross-feature import returned `exit 0` (blinded configuration/parser)!"
    return None


def _probe_ruff_canary(root: Path) -> str | None:
    ruff = find_tool(root, ("ruff",))
    if not ruff:
        return "Missing `ruff` binary."
    with tempfile.TemporaryDirectory(prefix="fw_canary_py_") as td:
        p = Path(td) / "tests" / "poison_test.py"
        p.parent.mkdir(parents=True)
        noqa_tag = "# no" + "qa: PLR1702"
        p.write_text(
            "def f(xs, a, b, c, d):\n"
            "    for x in xs:\n"
            "        if a:\n"
            "            if b:\n"
            "                if c:\n"
            "                    if d:\n"
            f"                        return x  {noqa_tag}\n",
            encoding="utf-8",
        )
        res = _run_proc([ruff, "check", "--config", str(CONFIGS_DIR / "ruff.toml"), "--ignore-noqa", str(p)], cwd=Path(td))
        if res.returncode == 0:
            return "`ruff` Canary Probe FAILED: 5-level nested block in `tests/` with `# noqa` returned `exit 0`!"
    return None


def _probe_biome_oxlint_canary(root: Path) -> str | None:
    biome = find_tool(root, ("biome",))
    oxlint = find_tool(root, ("oxlint",))
    if not biome or not oxlint:
        return "Missing `biome` or `oxlint` binary."
    with tempfile.TemporaryDirectory(prefix="fw_canary_ts_") as td:
        d = Path(td)
        barrel = d / "barrel.ts"
        barrel.write_text("export * from './deep';\n", encoding="utf-8")
        (d / "deep.ts").write_text(
            "export function nest(a:boolean,b:boolean,c:boolean,d:boolean,e:boolean){"
            "if(a){if(b){if(c){if(d){if(e){return 1;}}}}}return 0;}\n",
            encoding="utf-8",
        )
        rb = _run_proc([*_cmd_prefix(biome), "check", "--config-path", str(CONFIGS_DIR / "biome.json"), str(barrel)], cwd=d)
        ro = _run_proc([*_cmd_prefix(oxlint), "-c", str(CONFIGS_DIR / "oxlint.json"), str(d / "deep.ts")], cwd=d)
        if rb.returncode == 0:
            return "`biome` Canary Probe FAILED: `export *` barrel returned `exit 0`!"
        if ro.returncode == 0:
            return "`oxlint` Canary Probe FAILED: 5-level nested TS function returned `exit 0`!"
    return None


def run_canary_probes(root: Path, targets: dict[str, Any]) -> list[str]:
    failures: list[str] = []
    if targets["frontend_apps"]:
        for err in (_probe_depcruise_canary(root, targets["frontend_apps"][0]), _probe_biome_oxlint_canary(root)):
            if err:
                failures.append(err)
    if targets["py_files"]:
        err = _probe_ruff_canary(root)
        if err:
            failures.append(err)
    return failures


def _load_topology_manifest(root: Path) -> dict[str, Any]:
    fp = root / "guardrails.topology.json"
    if not fp.is_file():
        return {}
    try:
        return json.loads(fp.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        return {"_parse_error": f"Invalid `guardrails.topology.json`: {exc}"}


def _filter_staged_for_exts(staged: list[str] | None, exts: set[str], prefix: str = "") -> list[str]:
    if staged is None:
        return []
    out = []
    for rel in staged:
        if Path(rel).suffix.lower() in exts and (not prefix or rel.startswith(prefix)):
            out.append(rel[len(prefix) :] if prefix else rel)
    return out


def _is_git_worktree(root: Path) -> bool:
    return _run_proc(["git", "rev-parse", "--is-inside-work-tree"], cwd=root).stdout.strip() == "true"


def _build_ai_gate_cmd(root: Path, staged_only: bool, diff_range: str | None, snapshot_only: bool = False) -> list[str]:
    if snapshot_only:
        return [sys.executable, str(GATE_SCRIPT), "--root", str(root), "--snapshot", "--skip-oss-subgates"]
    gcmd = [sys.executable, str(GATE_SCRIPT), "--root", str(root), "--strict-batch", "--skip-oss-subgates"]
    if diff_range:
        return [*gcmd, "--diff-range", diff_range]
    if not staged_only and not _run_proc(["git", "diff", "--cached", "--name-only"], cwd=root).stdout.strip():
        return [*gcmd, "--diff-range", "HEAD~1..HEAD"]
    return gcmd


def _collect_md_link_targets(root: Path) -> list[str]:
    targets = [
        p.relative_to(root).as_posix()
        for p in (root / "AGENTS.md", root / "README.md", *root.rglob("AGENTS.md"))
        if p.is_file() and not (set(p.relative_to(root).parts) & PRUNE_DIRS)
    ]
    if (root / "docs").is_dir():
        targets.append("docs/")
    return sorted(set(targets))


def _gitleaks_args(staged_only: bool, diff_range: str | None, snapshot_only: bool) -> list[str]:
    if snapshot_only:
        return ["detect", "--no-git", "--source", ".", "--no-banner", "--redact"]
    if staged_only or not diff_range:
        return ["protect", "--staged", "--no-banner", "--redact"]
    return ["detect", "--source", ".", f"--log-opts={diff_range}", "--no-banner", "--redact"]


def _run_common_gates(root: Path, staged_only: bool, diff_range: str | None, snapshot_only: bool = False) -> list[tuple[str, int, str]]:
    results: list[tuple[str, int, str]] = []
    if GATE_SCRIPT.is_file():
        r = _run_proc(_build_ai_gate_cmd(root, staged_only, diff_range, snapshot_only), cwd=root)
        label = "AI Behavioral & Snapshot Hygiene Gate (full-tree)" if snapshot_only else "AI Behavioral & Atomic-Batch Gate (<=20 hard cap)"
        results.append((label, r.returncode, r.stdout + r.stderr))

    gitleaks = find_tool(root, ("gitleaks",))
    if not gitleaks:
        results.append(("Gitleaks Secret Scan", 1, "Missing `gitleaks` binary."))
    else:
        r = _run_proc([gitleaks, *_gitleaks_args(staged_only, diff_range, snapshot_only)], cwd=root)
        results.append(("Gitleaks Secret Scan", r.returncode, r.stdout + r.stderr))

    for label, tool_names, req_file, extra_args in (
        ("Symmetric Directory Whitelist (ls-lint)", ("ls-lint",), ".ls-lint.yml", []),
        ("AST-Grep Negative-Scope Architecture Gate", ("ast-grep", "sg"), "sgconfig.yml", ["scan", "--config", str(root / "sgconfig.yml")]),
        ("Whole-Repo Token Clone Gate (jscpd <=1%)", ("jscpd",), None, ["--config", str(CONFIGS_DIR / "jscpd.json"), "--silent", "."]),
    ):
        tbin = find_tool(root, tool_names)
        if tbin and (req_file is None or (root / req_file).is_file()):
            r = _run_proc([*_cmd_prefix(tbin), *extra_args], cwd=root)
            results.append((label, r.returncode, r.stdout + r.stderr))

    lychee = find_tool(root, ("lychee",))
    md_targets = _collect_md_link_targets(root) if lychee else []
    if lychee and md_targets:
        r = _run_proc([lychee, "--config", str(CONFIGS_DIR / "lychee.toml"), "--offline", "--no-progress", *md_targets], cwd=root)
        results.append(("Offline Doc & AGENTS.md Link Gate (lychee)", r.returncode, r.stdout + r.stderr))
    return results


def _run_python_gates(root: Path, py_files: list[str], staged: list[str] | None) -> list[tuple[str, int, str]]:
    targets = _filter_staged_for_exts(staged, {".py"}) if staged is not None else py_files
    if not targets:
        return []
    results: list[tuple[str, int, str]] = []
    ruff = find_tool(root, ("ruff",))
    if ruff:
        r = _run_proc([ruff, "check", "--config", str(CONFIGS_DIR / "ruff.toml"), "--ignore-noqa", *targets], cwd=root)
        results.append(("Control-Plane Python Ruff (PLR1702<=4, --ignore-noqa, ALL .py)", r.returncode, r.stdout + r.stderr))
    else:
        results.append(("Control-Plane Python Ruff", 1, "Missing `ruff` binary."))

    cpx = find_tool(root, ("complexipy",))
    if cpx:
        with tempfile.TemporaryDirectory(prefix="fw_cpx_run_") as td:
            abs_targets = [str(root / p) for p in targets if (root / p).is_file()]
            r = _run_proc([cpx, "--max-complexity-allowed", "20", "--failed", *abs_targets], cwd=Path(td))
            results.append(("Control-Plane Python Cognitive Complexity (<=20, ALL .py)", r.returncode, r.stdout + r.stderr))
    else:
        results.append(("Control-Plane Python Cognitive Complexity", 1, "Missing `complexipy` binary."))
    return results


def _run_frontend_gates(root: Path, fe_apps: list[Path], staged: list[str] | None) -> list[tuple[str, int, str]]:
    results: list[tuple[str, int, str]] = []
    biome = find_tool(root, ("biome",))
    oxlint = find_tool(root, ("oxlint",))
    depcruise = find_tool(root, ("depcruise",))
    knip = find_tool(root, ("knip",))

    for fe in fe_apps:
        rel_fe = fe.relative_to(root).as_posix()
        prefix = "" if fe == root else f"{rel_fe}/"
        if staged is not None and not _filter_staged_for_exts(staged, JS_TS_EXTS, prefix):
            continue
        tag = rel_fe if fe != root else "root"
        if biome:
            r = _run_proc([*_cmd_prefix(biome), "check", "--config-path", str(CONFIGS_DIR / "biome.json"), "src"], cwd=fe)
            results.append((f"Control-Plane Biome ({tag}: .ts<=20/.tsx<=30, noBarrelFile, noExplicitAny)", r.returncode, r.stdout + r.stderr))
        if oxlint:
            r = _run_proc([*_cmd_prefix(oxlint), "-c", str(CONFIGS_DIR / "oxlint.json"), "src"], cwd=fe)
            results.append((f"Control-Plane Oxlint ({tag}: max-depth<=4, React Hooks)", r.returncode, r.stdout + r.stderr))
        if depcruise:
            r = _run_proc([*_cmd_prefix(depcruise), "--config", str(CONFIGS_DIR / "depcruise.cjs"), "src"], cwd=fe)
            results.append((f"Control-Plane Dependency-Cruiser 3-Tier DAG ({tag})", r.returncode, r.stdout + r.stderr))
        if knip and ((fe / "knip.json").is_file() or (root / "knip.json").is_file()):
            r = _run_proc([*_cmd_prefix(knip), "--no-progress"], cwd=fe)
            results.append((f"Knip Zero Dead-Export Gate ({tag})", r.returncode, r.stdout + r.stderr))
    return results


def _run_rust_gates(root: Path, cargo_roots: list[Path], staged: list[str] | None, skip_clippy: bool, skip_dag: bool, topo_cfg: dict[str, Any]) -> list[tuple[str, int, str]]:
    if not cargo_roots or (staged is not None and not _filter_staged_for_exts(staged, {".rs"})):
        return []
    results: list[tuple[str, int, str]] = []
    cargo = find_tool(root, ("cargo",))
    if not cargo:
        return [("Control-Plane Rust Gates", 1, "Missing `cargo` binary.")]

    if not skip_clippy:
        clippy_env = dict(os.environ, CLIPPY_CONF_DIR=str(CONFIGS_DIR))
        flags = ["--", "-F", "dead_code", "-F", "unused_imports", "-F", "clippy::excessive_nesting", "-F", "clippy::cognitive_complexity"]
        for ws in cargo_roots:
            tag = ws.relative_to(root).as_posix()
            r1 = _run_proc([cargo, "clippy", "--workspace", "--lib", "--bins", *flags], cwd=ws, env=clippy_env)
            results.append((f"Control-Plane Clippy -F ({tag} lib/bins: nesting<=6, cognitive<=30, 0 dead_code)", r1.returncode, r1.stdout + r1.stderr))
            r2 = _run_proc([cargo, "clippy", "--workspace", "--tests", *flags], cwd=ws, env=clippy_env)
            results.append((f"Control-Plane Clippy -F ({tag} tests: nesting<=6, cognitive<=30, 0 dead_code)", r2.returncode, r2.stdout + r2.stderr))

    if not skip_dag:
        dag_errs = check_rust_three_tier_dag(root, cargo_roots, topo_cfg)
        results.append(("Control-Plane Rust 3-Tier Topology DAG (cargo-modules)", 1 if dag_errs else 0, "\n".join(dag_errs)))
    return results


def _get_staged_files(root: Path) -> list[str]:
    res = subprocess.run(["git", "-c", "core.quotepath=false", "diff", "--cached", "--name-only", "-z"], cwd=root, capture_output=True)
    return [p for p in res.stdout.decode("utf-8", errors="replace").split("\0") if p]


def execute_guardrails(
    root: Path,
    *,
    staged_only: bool = False,
    diff_range: str | None = None,
    snapshot_only: bool = False,
    canary_only: bool = False,
    skip_clippy: bool = False,
    skip_rust_dag: bool = False,
) -> dict[str, Any]:
    root = root.resolve()
    targets = discover_workspace_targets(root)
    topo_cfg = _load_topology_manifest(root)
    if "_parse_error" in topo_cfg:
        return {"overall": "BLOCKED", "steps": [("Topology Manifest", 1, topo_cfg["_parse_error"])]}

    canaries = run_canary_probes(root, targets)
    if canary_only or canaries:
        steps = [("Live Canary Toolchain Self-Verification", 1 if canaries else 0, "\n".join(canaries) or "All active OSS guardrail probes exited 1 on poisoned inputs.")]
        if canary_only or canaries:
            return {"overall": "BLOCKED" if canaries else "PASS", "steps": steps}

    use_snapshot = snapshot_only or (not staged_only and not diff_range and not _is_git_worktree(root))
    staged = _get_staged_files(root) if (staged_only and not use_snapshot) else None
    steps = [
        *_run_common_gates(root, staged_only, diff_range, use_snapshot),
        *_run_python_gates(root, targets["py_files"], staged),
        *_run_frontend_gates(root, targets["frontend_apps"], staged),
        *_run_rust_gates(root, targets["cargo_roots"], staged, skip_clippy, skip_rust_dag, topo_cfg),
    ]
    failed = any(rc != 0 for _, rc, _ in steps)
    return {"overall": "BLOCKED" if failed else "PASS", "steps": steps}


def main() -> int:
    parser = argparse.ArgumentParser(description="Immutable Control-Plane OSS Guardrail Engine & 3-Tier DAG Runner.")
    parser.add_argument("--root", default=".", help="Repository root")
    parser.add_argument("--staged", action="store_true", help="Fast pre-commit mode (scope linters to staged files; skip heavy Rust DAG)")
    parser.add_argument("--diff-range", help="Git commit range for Tier-2 Pro Grader post-commit audits (e.g. `HEAD~1..HEAD`)")
    parser.add_argument("--snapshot", action="store_true", help="Full-tree snapshot audit (auto-enabled in gitless archive/container trees)")
    parser.add_argument("--canary", action="store_true", help="Run live canary poison self-verification on active OSS tools only")
    parser.add_argument("--skip-clippy", action="store_true", help="Skip cargo clippy during rapid inner-loop checks")
    parser.add_argument("--skip-rust-dag", action="store_true", help="Skip cargo-modules 3-tier DAG check")
    parser.add_argument("--format", choices=("md", "json"), default="md")
    args = parser.parse_args()

    rep = execute_guardrails(
        Path(args.root),
        staged_only=args.staged,
        diff_range=args.diff_range,
        snapshot_only=args.snapshot,
        canary_only=args.canary,
        skip_clippy=args.skip_clippy,
        skip_rust_dag=(args.skip_rust_dag or args.staged),
    )
    if args.format == "json":
        print(json.dumps(rep, ensure_ascii=False, indent=2))
    else:
        print(f"# Immutable Control-Plane Guardrails: **{rep['overall']}**")
        for name, rc, out in rep["steps"]:
            icon = "PASS" if rc == 0 else f"BLOCKED (exit={rc})"
            print(f"- **[{icon}]** {name}")
            if rc != 0 and out.strip():
                tail = "\n".join(f"    {ln}" for ln in out.strip().splitlines()[-20:])
                print(tail)
    return 0 if rep["overall"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
