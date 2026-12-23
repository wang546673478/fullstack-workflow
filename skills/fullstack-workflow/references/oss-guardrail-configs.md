# Best-in-Class OSS Hard Guardrail Config Templates (全开源硬门禁装配清单：重嵌套复杂度、零消音、全仓无盲区)

Never hand-write multi-language regex parsers, bracket counters, or `information_schema` SQL scripts. Assemble these battle-tested OSS tools for **every** language stack detected in the repository, enforce **100% hard exit-code blocking (`error` / `-F`, NEVER downgrade to `warn` / `-W`)**, and keep `pre_commit_gate.py` strictly for AI-specific behavioral failure modes (empty-stage fake passes, `MM`/`RM` partial staging, non-zero `skipped`/`ignored` tests, SHA-256 Frozen-Tree checks, `*[-_]part1`/`*[-_]remaining`/`*[-_]supplement` splits, 0-line files, zero-definition forwarding shells, multi-line inline suppressions, substantive-vs-mechanical batch size, and compiler-semantic `cargo-modules` DOT cycle checks).

---

## 0. Step-0 Self-Check & Mandatory Auto-Install Gate (`--verify-ready`)

Before modifying **any** business code, run:

```bash
python ~/.agents/skills/fullstack-workflow/scripts/scan_repo_context.py --root . --verify-ready
```

`--verify-ready` verifies **both** binary availability AND config content fingerprints (blocking 0-byte empty `{}` configs, `warn`/`off` downgrades, missing `preview = true` on Ruff `PLR1702`, and fake `exit 0` `.git/hooks/pre-commit` scripts). If it exits `1`, **auto-install every missing OSS tool and wire the exact configs below, then re-run `--verify-ready` until it exits `0`**:

- **System Binaries (Secrets, Offline Doc-Link Check & Git Hooks)**:
  ```bash
  # Windows (winget — non-interactive auto-install):
  winget install --id Gitleaks.Gitleaks -e --accept-source-agreements --accept-package-agreements
  winget install --id lycheeverse.lychee -e --accept-source-agreements --accept-package-agreements
  winget install --id EvilMartians.Lefthook -e --accept-source-agreements --accept-package-agreements
  # macOS (brew):
  brew install gitleaks lychee lefthook
  ```
- **Frontend / Node / Monorepo (root `package.json` or nested `frontend/package.json`)**:
  ```bash
  npm install -D @biomejs/biome oxlint knip dependency-cruiser @ls-lint/ls-lint jscpd @ast-grep/cli lefthook
  npx lefthook install
  ```
  *(Monorepo tip: If `package.json` lives inside `frontend/` or `apps/web/` rather than repo root, either add a minimal root dev-tooling `package.json` or invoke `./frontend/node_modules/.bin/<tool>` directly in `lefthook.yml`—never run bare `npx` at a root without `node_modules`, which stalls for seconds on Windows or fails offline!)*
- **Python (whenever ANY `.py` file exists in repo — including `scripts/` or `deploy/`!)**:
  ```bash
  uv tool install ruff && uv tool install complexipy
  # Add `uv tool install tach` when the repo contains a multi-module Python package (`__init__.py`)
  ```
- **Rust (`rustup` + `cargo-modules`)**:
  ```bash
  rustup component add clippy
  cargo binstall -y cargo-modules || cargo install cargo-modules --locked
  ```

---

## 1. Unified Staged-File Hard Hook Runner (`lefthook.yml` — Fast Local Binaries, Clean Every Touched File)

Runs whole-file hard checks (`error` / `-F`) on every staged file (`{staged_files}`). Pass `--skip-oss-subgates` to `pre_commit_gate.py` inside `lefthook.yml` so `gitleaks` and `lychee` execute once in parallel rather than twice (standalone `pre_commit_gate.py` runs them automatically). Also ignore `.complexipy_cache/` and `.ruff_cache/` in `.gitignore`.

```yaml
# lefthook.yml (Install hook into .git/hooks/pre-commit: npx lefthook install)
# Note: If node_modules lives in `frontend/`, replace `./node_modules/.bin/` with `./frontend/node_modules/.bin/`.
pre-commit:
  parallel: true
  commands:
    ai-guard:
      run: python -c "import pathlib,subprocess,sys; s=pathlib.Path.home()/'.agents/skills/git-workflow/scripts/pre_commit_gate.py'; sys.exit(subprocess.call([sys.executable,str(s),'--root','.','--skip-oss-subgates']))"
    secrets:
      run: gitleaks protect --staged --no-banner --redact
    dir-whitelist:
      run: ./node_modules/.bin/ls-lint
    doc-links:
      run: lychee --config lychee.toml --offline --no-progress --include-fragments AGENTS.md README.md docs/
    ts-biome:
      glob: "**/*.{ts,tsx,js,jsx,mjs,cjs,mts,cts}"
      run: ./node_modules/.bin/biome check --no-errors-on-unmatched {staged_files}
    ts-oxlint-nesting:
      glob: "**/*.{ts,tsx,js,jsx,mjs,cjs,mts,cts}"
      run: ./node_modules/.bin/oxlint -c .oxlintrc.json {staged_files}
    ts-knip:
      glob: "**/*.{ts,tsx,js,jsx,mjs,cjs,mts,cts}"
      run: ./node_modules/.bin/knip --no-progress
    ts-dag:
      glob: "**/*.{ts,tsx,js,jsx}"
      run: ./node_modules/.bin/depcruise --config .dependency-cruiser.cjs frontend/src
    rust-clippy:
      glob: "**/*.rs"
      run: cargo clippy --workspace --all-targets -- -F dead_code -F unused_imports -F clippy::excessive_nesting -F clippy::cognitive_complexity
    py-ruff:
      glob: "**/*.py"
      run: ruff check --ignore-noqa {staged_files}
    py-cognitive:
      glob: "**/*.py"
      run: complexipy --max-complexity-allowed 20 {staged_files}
    ast-rules:
      run: ./node_modules/.bin/ast-grep scan --config sgconfig.yml
    clones:
      glob: "**/*.{rs,ts,tsx,js,jsx,py,go}"
      run: ./node_modules/.bin/jscpd --config .jscpd.json --silent .

pre-push:
  parallel: true
  commands:
    rust-module-dag:
      glob: "**/*.rs"
      run: python -c "import pathlib,subprocess,sys; s=pathlib.Path.home()/'.agents/skills/git-workflow/scripts/pre_commit_gate.py'; sys.exit(subprocess.call([sys.executable,str(s),'--root','.','--check-rust-dag','--skip-oss-subgates']))"
```

---

## 2. Calibrated Nesting Depth (`<=4`), Cognitive Complexity (`<=20` / JSX & Rust `<=30`) & Compiler-Forbid Dead Code

**Empirical Calibration (Zero Good-Code False Positives, Zero Monster Functions)**:
- **Why no 500L file / 150L function death caps**: Cohesive flat single-page forms (`400–800L` JSX) and flat serial SQL transactions (`200–300L` sequential `.await?` steps) are far cleaner intact than sliced into 6 artificial helper files. `pre_commit_gate.py` leaves files `<= 800L` 100% warning-free (`801–1200L` soft notice, `> 1200L` hard god-file cap).
- **Cross-Language Nesting Calibration (`<= 4` control-flow levels inside functions)**: TS `oxlint` (`max-depth: 4`) and Python `ruff` (`max-nested-blocks = 4`) count from `0` inside a function body. Rust Clippy `excessive_nesting` counts outer `impl Foo {` (`1`) + `fn bar() {` (`2`), so **`clippy.toml` MUST set `excessive-nesting-threshold = 6`** (`6 - 2 = 4` control-flow levels inside methods—eliminating guard-clause false positives!).
- **Cross-Language Cognitive Complexity Calibration**: Pure logic files (`.ts`, `.js`, `.py`, `.go`) hard-block at **`<= 20`**. React JSX components (`.tsx`/`.jsx`, where `{cond && <X/>}` and `??` accumulate branch points) and Rust functions (where `.await?` expands in HIR) hard-block at **`<= 30`**—preserving flat forms and serial ledger transactions while crushing `50–200+` god components!

### A. TypeScript / JavaScript — `biome.json` + `.oxlintrc.json` (Both Hard `"error"`)

`biome.json` (`.ts` cognitive `<= 20`, `.tsx` JSX cognitive `<= 30`, Tailwind v4 CSS safe, bans business barrel shells while exempting UI design-system primitive entrypoints):
```json
{
  "$schema": "./node_modules/@biomejs/biome/configuration_schema.json",
  "files": {
    "includes": ["**/*.ts", "**/*.tsx", "**/*.js", "**/*.jsx", "**/*.mjs", "**/*.cjs", "**/*.mts", "**/*.cts"]
  },
  "formatter": { "enabled": false },
  "assist": { "enabled": false },
  "css": {
    "parser": { "tailwindDirectives": true },
    "linter": { "enabled": false }
  },
  "linter": {
    "enabled": true,
    "rules": {
      "recommended": false,
      "complexity": {
        "noExcessiveCognitiveComplexity": {
          "level": "error",
          "options": { "maxAllowedComplexity": 20 }
        }
      },
      "performance": {
        "noBarrelFile": "error",
        "noReExportAll": "error"
      },
      "suspicious": {
        "noExplicitAny": "error"
      }
    }
  },
  "overrides": [
    {
      "includes": ["**/*.tsx", "**/*.jsx"],
      "linter": {
        "rules": {
          "complexity": {
            "noExcessiveCognitiveComplexity": {
              "level": "error",
              "options": { "maxAllowedComplexity": 30 }
            }
          }
        }
      }
    },
    {
      "includes": ["**/components/ui/index.ts", "**/components/common/index.ts", "**/layouts/index.ts"],
      "linter": {
        "rules": {
          "performance": {
            "noBarrelFile": "off"
          }
        }
      }
    }
  ]
}
```

`.oxlintrc.json` (disables noisy default/experimental rule categories so it strictly enforces `max-depth <= 4` and core React Hooks):
```json
{
  "$schema": "./node_modules/oxlint/configuration_schema.json",
  "plugins": ["react", "typescript"],
  "categories": {
    "correctness": "off",
    "suspicious": "off",
    "pedantic": "off",
    "style": "off"
  },
  "rules": {
    "eslint/max-depth": ["error", { "max": 4 }],
    "react/exhaustive-deps": "error",
    "react/rules-of-hooks": "error"
  },
  "ignorePatterns": ["**/dist/**", "**/node_modules/**", "**/*.test.*", "**/*.spec.*"]
}
```

### B. Rust — `clippy.toml` + Compiler-Native `-F` (`Forbid` Overrides All `#[allow]` & `#[expect]`)

Place `clippy.toml` at Cargo workspace root:
```toml
# clippy.toml
# Clippy counts outer `impl` (1) + `fn` (2), so 6 = max 4 control-flow nesting levels inside methods.
excessive-nesting-threshold = 6
# Calibrated to 30 for Rust `.await?` HIR expansion in flat serial DB transactions (hard-blocks >30).
cognitive-complexity-threshold = 30
```

Run in `lefthook.yml`, local gate runner, and CI using **`-F` (`forbid`, NOT `-D` or `-W`!)** so `#![allow(...)]`, `#[allow(...)]`, and `#[expect(...)]` all fail compilation with `E0453`:
```bash
cargo clippy --workspace --all-targets -- \
  -F dead_code \
  -F unused_imports \
  -F clippy::excessive_nesting \
  -F clippy::cognitive_complexity
```

### C. Python — `ruff.toml` (`preview = true` + `--ignore-noqa`) + `complexipy`

**Critical**: Ruff's `PLR1702` (`too-many-nested-blocks`) is a preview rule—omitting `preview = true` causes `PLR1702` to silently do nothing! Always include `preview = true` + `explicit-preview-rules = true` and ignore `E501` line-width noise:
```toml
# ruff.toml — Whole-repo Python coverage (including scripts/ and deploy/!)
[lint]
preview = true
explicit-preview-rules = true
select = ["E", "F", "PLR1702", "RUF100"]
ignore = ["E501"]

[lint.pylint]
max-nested-blocks = 4
```
Run with **`--ignore-noqa`** (omit `--config ruff.toml` if storing `[tool.ruff.lint]` inside `pyproject.toml`):
```bash
ruff check --ignore-noqa .
complexipy --max-complexity-allowed 20 .
```

### D. Go — `.golangci.yml` (v2)
Enable `gocognit` (`min-complexity: 20`), `nestif` (`min-complexity: 4`), `unused`, and **`nolintlint`** (`allow-unused: false`, `require-explanation: true`, `require-specific: true`).

---

## 3. True Top-Level Directory Whitelists & Compiler/AST Module DAG

### A. Symmetric Top-Level Directory Whitelist — `.ls-lint.yml`
Plain `.dir: kebab-case` only checks casing and allows arbitrary rogue folders (`temp-dump/`, `misc_v2/`). Use `regex:^...$` on each production source root to **hard-lock the exact allowed top-level directories**, plus `/*:` for recursive naming hygiene:

```yaml
# .ls-lint.yml — Locks top-level directory whitelists AND recursive naming across all layers
ls:
  frontend/src:
    .dir: regex:^(app|pages|layouts|components|features|services|shared|config|styles|locales|assets)$
  frontend/src/*:
    .dir: kebab-case
    .ts: kebab-case | camelCase | PascalCase
    .tsx: PascalCase | kebab-case
  backend/service/src:
    .dir: regex:^(http|modules|infra|config|middleware)$
    .rs: snake_case
  backend/service/src/*:
    .dir: snake_case
    .rs: snake_case
  backend/storage/src:
    .dir: regex:^(repos|migrations|models|ports)$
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

### B. Frontend Feature Isolation & Runtime-Only Acyclic DAG — `.dependency-cruiser.cjs`
Uses `(^|/)src/...` so it works identically whether invoked from repo root (`depcruise frontend/src`) or inside `frontend/` (`depcruise src`), and sets `preCompilationOnly: false` + `tsPreCompilationDeps: "specify"` so TypeScript compile-time-erased `import type` references never trigger false circular-dependency blocks:

```javascript
/** @type {import('dependency-cruiser').IConfiguration} */
module.exports = {
  forbidden: [
    {
      name: "no-circular",
      severity: "error",
      from: {},
      to: { circular: true, preCompilationOnly: false }
    },
    {
      name: "no-cross-feature-imports",
      severity: "error",
      from: { path: "(^|/)src/features/([^/]+)/" },
      to: { path: "(^|/)src/features/", pathNot: "(^|/)src/features/$2/" }
    },
    {
      name: "features-must-not-import-app",
      severity: "error",
      from: { path: "(^|/)src/features/" },
      to: { path: "(^|/)src/app/" }
    }
  ],
  options: {
    doNotFollow: { path: "node_modules" },
    tsPreCompilationDeps: "specify"
  }
};
```

### C. Rust Module-Only DAG — `cargo-modules` DOT + `pre_commit_gate.py --check-rust-dag`
**Do NOT pass `--acyclic` directly to `cargo-modules`**: upstream `cargo-modules --acyclic` checks the unfiltered HIR graph first and false-positives on every struct with `new()` or fields (`Struct -> Struct::new -> Struct` `owns`+`uses` loop). Instead, `pre_commit_gate.py --check-rust-dag` invokes `cargo modules dependencies -p <crate> --lib --no-externs --no-sysroot --no-owns`, rolls item `uses` edges up to their enclosing `mod` nodes, and runs Tarjan cycle detection:
```bash
python ~/.agents/skills/git-workflow/scripts/pre_commit_gate.py --root . --check-rust-dag --skip-oss-subgates
```

### D. Python Package Boundaries & DAG — `tach.toml`
When the repository contains a multi-module Python package (`__init__.py`), configure `tach.toml` and run `tach check` (`uv tool install tach`) to enforce unidirectional domain imports and zero circular dependencies (standalone `scripts/` or `deploy/` utilities do not require `tach`).

---

## 4. Whole-Repo Clone Detection, AST Rules, Dead Exports & Offline Doc Links

- **Whole-Repo Token-Normalized Clone Detection (`.jscpd.json` — Never Pass `{staged_files}`!)**:
  Passing `{staged_files}` to `jscpd` compares staged files *only against each other*, missing 100% of code copied from unstaged files! Always scan `.` (`<1s` with ignores) and keep `threshold` tight (`1`):
  ```json
  {
    "threshold": 1,
    "minLines": 15,
    "minTokens": 80,
    "reporters": ["console"],
    "ignore": [
      "**/node_modules/**", "**/target/**", "**/dist/**", "**/.venv/**",
      "**/.complexipy_cache/**", "**/migrations/**", "**/locales/**", "**/i18n/**",
      "**/*.d.ts", "**/*.test.*", "**/*.spec.*", "**/tests/**", "**/*_tests.rs"
    ],
    "absolute": false
  }
  ```
- **Cross-Language Architecture Rules (`sgconfig.yml` + `rules/ast-grep/`)**:
  Create `rules/ast-grep/` (must exist on disk!) with at least one project boundary rule (e.g. `no-raw-fetch-outside-transport.yml` or `no-sql-outside-repos.yml`):
  ```yaml
  # sgconfig.yml
  ruleDirs:
    - rules/ast-grep
  ```
- **TS/JS Dead Exports & Zero-Reference Shells (`knip.json`)**:
  ```json
  {
    "$schema": "https://unpkg.com/knip@6/schema.json",
    "workspaces": {
      "frontend": {
        "entry": ["src/main.tsx", "src/index.tsx", "tests/**/*.test.{ts,tsx,js,mjs}"],
        "project": ["src/**/*.{ts,tsx,js,jsx}"],
        "ignore": ["src/locales/**"]
      }
    }
  }
  ```
  *(For single-root frontend repos without `frontend/`, place `entry`/`project`/`ignore` at the top level of `knip.json`.)*
- **Offline Markdown, `AGENTS.md` & SSOT Link Verification (`lychee.toml`)**:
  Write **all** repository file references inside `AGENTS.md`, nested `**/AGENTS.md`, and live SSOT docs as standard relative Markdown links (`[label](relative/path.rs)` or `[doc](stages/stage-1-ssot.md#section)`—**never** append `:30` line numbers like `[file](path.rs:30)` which `lychee` treats as a broken filename!):
  ```toml
  # lychee.toml — Fast offline verification of active SSOTs & AGENTS.md while excluding historical archives
  offline = true
  include_fragments = true
  no_progress = true
  exclude_path = ["docs/archive", "node_modules", "target", "dist", ".venv", ".complexipy_cache"]
  ```
- **30-Day Git Churn Conflict Hotspots** (decide whether an `800–1200L` file actually needs splitting):
  - Bash/zsh: `git log --since="30 days ago" --no-merges --name-only --pretty=format: | sort | uniq -c | sort -rn | head -n 15`
  - PowerShell: `git log --since="30 days ago" --no-merges --name-only --pretty=format: | Where-Object { $_ } | Group-Object | Sort-Object Count -Descending | Select-Object -First 15 Count, Name`
