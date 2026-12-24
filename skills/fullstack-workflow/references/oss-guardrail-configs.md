# First-Principles Control-Plane OSS Guardrails & Minimal Project Topology (`v2.0`)

**Core Axiom — Never Let the Athlete Hold the Referee's Ruler**:
Do **not** scatter 11 mutable complexity/linter configs across the target repository where a lazy model can slip in `per-file-ignores = ["PLR1702"]`, narrow `complexipy` globs to skip `tests/`, downgrade `error` to `warn`, or blind `dependency-cruiser` under TypeScript 7 with `preCompilationOnly: false`.

In `fullstack-workflow v2.0`:
- **Control-Plane (Immutable inside Skill)**: `skills/fullstack-workflow/scripts/run_guardrails.py` + read-only `skills/fullstack-workflow/configs/{biome.json, oxlint.json, ruff.toml, clippy.toml, depcruise.cjs, jscpd.json, lychee.toml}` enforce calibrated thresholds across **every file in the repository**.
- **Data-Plane (Minimal Project Topology inside Repo)**: The repository holds **only** a delegating `lefthook.yml` and 3–4 project-topology manifests (`.ls-lint.yml`, `sgconfig.yml` + `rules/ast-grep/`, `knip.json`, plus optional `guardrails.topology.json` / `tach.toml`).

---

## 0. Step-0 Readiness & Live Canary Self-Verification (`--verify-ready`)

Before editing **any** business code, run:

```bash
python ~/.agents/skills/fullstack-workflow/scripts/scan_repo_context.py --root . --verify-ready
```

`--verify-ready` verifies:
1. All stack-required OSS binaries are installed (`PATH`, `~/.cargo/bin`, `~/.local/bin`, WinGet, or workspace `node_modules/.bin`);
2. `lefthook.yml` delegates directly to `run_guardrails.py` (with both `pre-commit` and `pre-push` hooks wired) and `.git/hooks/pre-commit` is installed;
3. Project topology manifests (`.ls-lint.yml` with `regex:^...$`, `sgconfig.yml`, `knip.json`) are valid;
4. **Live Canary Poison Probes**: Executes real 0.5s poison tests in `tempfile` proving `depcruise` blocks circular/cross-feature TS imports under the active TS/SWC toolchain, `ruff --ignore-noqa` blocks 5-level `tests/` nesting, and `biome`/`oxlint` block barrel exports and deep nesting.

### One-Command OSS Toolchain Installation (when `--verify-ready` reports missing binaries)

- **System Binaries (`gitleaks`, `lychee`, `lefthook`)**:
  ```bash
  # Windows (winget):
  winget install --id Gitleaks.Gitleaks -e --accept-source-agreements --accept-package-agreements
  winget install --id lycheeverse.lychee -e --accept-source-agreements --accept-package-agreements
  winget install --id EvilMartians.Lefthook -e --accept-source-agreements --accept-package-agreements
  # macOS (brew):
  brew install gitleaks lychee lefthook
  ```
- **Node / Frontend / Monorepo**:
  ```bash
  npm install -D @biomejs/biome oxlint knip dependency-cruiser @ls-lint/ls-lint jscpd @ast-grep/cli lefthook
  npx lefthook install
  ```
- **Python (whenever ANY `.py` file exists — including `scripts/`, `deploy/`, or `tests/`)**:
  ```bash
  uv tool install ruff && uv tool install complexipy
  # Add `uv tool install tach` when multi-module Python packages (`__init__.py`) exist
  ```
- **Rust (`clippy` + `cargo-modules`)**:
  ```bash
  rustup component add clippy
  cargo binstall -y cargo-modules || cargo install cargo-modules --locked
  ```

---

## 1. Delegating `lefthook.yml` (1-Line Control-Plane Entrypoint)

Place at repository root and run `npx lefthook install` (or `lefthook install`). Also add `.complexipy_cache/` and `.ruff_cache/` to `.gitignore`:

```yaml
# lefthook.yml — Delegates to immutable fullstack-workflow v2.0 Control-Plane Engine
pre-commit:
  commands:
    control-plane-staged:
      run: python -c "import pathlib,subprocess,sys; s=pathlib.Path.home()/'.agents/skills/fullstack-workflow/scripts/run_guardrails.py'; sys.exit(subprocess.call([sys.executable,str(s),'--root','.','--staged']))"

pre-push:
  commands:
    control-plane-full:
      run: python -c "import pathlib,subprocess,sys; s=pathlib.Path.home()/'.agents/skills/fullstack-workflow/scripts/run_guardrails.py'; sys.exit(subprocess.call([sys.executable,str(s),'--root','.']))"
```

- **Full-repo verification command** (for local gate checks and Tier-2 `Model: "pro"` independent Grader audits):
  ```bash
  # Full repo check (all files + compiler-semantic 3-tier Rust/TS DAG):
  python ~/.agents/skills/fullstack-workflow/scripts/run_guardrails.py --root .

  # Post-commit range audit for Tier-2 Pro Grader:
  python ~/.agents/skills/fullstack-workflow/scripts/run_guardrails.py --root . --diff-range <base>..HEAD
  ```

---

## 2. What the Immutable Control-Plane Enforces Automatically (`configs/*`)

1. **Calibrated Nesting (`<= 4`) & Cognitive Complexity (`<= 20` / JSX & Rust `<= 30`)**:
   - **TypeScript / React (`configs/biome.json` + `configs/oxlint.json`)**: `.ts`/`.js`/`.mjs` cognitive complexity `<= 20`, `.tsx`/`.jsx` `<= 30`, `noExplicitAny: "error"`, `noReExportAll: "error"`, `noBarrelFile: "error"` (exempting only `components/{ui,common}/index.ts` and `layouts/index.ts`), `eslint/max-depth <= 4`, and core React Hooks.
   - **Rust (`configs/clippy.toml` via `CLIPPY_CONF_DIR` + `-F`)**: `excessive-nesting-threshold = 6` (`6 - 2 = 4` levels inside `impl` methods) and `cognitive-complexity-threshold = 30`, run across **both `--lib --bins` and `--tests`** with compiler-forbid `-F dead_code -F unused_imports -F clippy::excessive_nesting -F clippy::cognitive_complexity` (`E0453` blocks every `#[allow]` / `#[expect]`).
   - **Python (`configs/ruff.toml` + `complexipy`)**: `preview = true` + `PLR1702` (`max-nested-blocks = 4`) + `E,F,RUF100` with `--ignore-noqa` and `complexipy --max-complexity-allowed 20` across **ALL `.py` files in the repo (production, deploy scripts, AND test suites — zero `PLR1702` `per-file-ignores`!)**.
2. **Compiler-Semantic 3-Tier Topology DAG (`Core -> Peers -> Shell`)**:
   - **Frontend (`configs/depcruise.cjs`)**: SWC-parsed (TS 5/6/7 safe — omits `preCompilationOnly: false` which silently blinds `depcruise` on TS 7!). Blocks all circular dependencies, blocks cross-feature `features/<A> -> features/<B>`, blocks `Peers`/`Core` importing `Shell` (`app/` or `pages/`), and blocks `Core` (`shared/`, `services/`, `components/ui/`) importing `features/`.
   - **Rust (`cargo-modules` HIR DOT in `run_guardrails.py`)**: Evaluates real compiler symbol edges (piercing `lib.rs` `pub use` re-export disguises!):
     - `Core` (`db`, `crypto`, `ports`, `error`, `http`, `infra`, `shared`, `types`) **must never** import `Peers` or `Shell`;
     - `Peers` (`modules/<domain>`, `repos/<domain>`, or domain peers) **must form a strict acyclic DAG across sibling domains** (cohesive intra-domain submodules may collaborate freely);
     - `Shell` (`app`, `hub`, `bin`) wires `Core` + `Peers` downward and **must never** be imported upward.
3. **Whole-Repo Hygiene & Strict Atomic Batches**:
   - Whole-repo token clone cap `threshold: 1` (`configs/jscpd.json`);
   - `lychee --offline` (`configs/lychee.toml` with `include_fragments = "anchor-only"`, `lychee v0.24+` safe);
   - Production files `<= 800L` free, `> 1200L` hard cap; mega test files `> 1500L` hard cap;
   - Strict single-domain atomic batch cap: **`<= 20` substantive logic files hard-blocked** (`--strict-batch`; pure `git mv` renames and multi-line `import`/`use` syncs auto-exempted).

---

## 3. Minimal Project-Topology Manifests (The Only Configs Inside Target Repos)

### A. Symmetric Top-Level Directory Whitelist — `.ls-lint.yml`
Hard-lock every production source root with `regex:^...$` (Note: in `ls-lint` v2, `.dir` checks the directory itself and direct children, so include `src` in the regex):

```yaml
# .ls-lint.yml
ls:
  frontend/src:
    .dir: regex:^(src|app|pages|layouts|components|features|services|shared|config|styles|locales|assets|themes)$
  frontend/src/*:
    .dir: kebab-case
    .ts: kebab-case | camelCase | PascalCase
    .tsx: PascalCase | kebab-case
  backend/service/src:
    .dir: regex:^(src|app|http|infra|modules|config|middleware)$
    .rs: snake_case
  backend/service/src/*:
    .dir: snake_case
    .rs: snake_case
  backend/storage/src:
    .dir: regex:^(src|repos|migrations|models|ports)$
    .rs: snake_case
  backend/storage/src/*:
    .dir: snake_case
    .rs: snake_case
  backend/domain/src:
    .dir: snake_case
    .rs: snake_case

ignore:
  - .git
  - node_modules
  - target
  - dist
  - .venv
  - .complexipy_cache
  - .ruff_cache
  - .jscpd
```

### B. Project AST Invariants (`sgconfig.yml` + `rules/ast-grep/`) & Dead-Export Entrypoints (`knip.json`)
- Create `sgconfig.yml` pointing to `rules/ast-grep/` with at least one architecture boundary rule (e.g., banning `sqlx::query*` outside `storage/src/repos/` and `db.rs`, or banning raw `fetch()` outside `services/`).
- Create `knip.json` declaring actual frontend `entry` and `project` globs.
- *(Optional)* `guardrails.topology.json`: Override custom Rust crate `core` / `shell` / `peer_containers` segment names when a project uses non-standard layer folder names:
  ```json
  {
    "rust_crates": {
      "my-service": { "shell": ["app"], "core": ["http", "infra", "error"], "peer_containers": ["modules"] }
    }
  }
  ```
