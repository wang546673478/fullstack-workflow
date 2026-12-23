# Best-in-Class OSS Hard Guardrail Config Templates (全开源硬门禁装配清单：重嵌套复杂度、零消音、全仓无盲区)

Never hand-write multi-language regex parsers, bracket counters, Tarjan cycle scripts, or `information_schema` SQL scripts. Assemble these battle-tested OSS tools for **every** language stack detected in the repository, enforce **100% hard exit-code blocking (`error` / `-F`, NEVER downgrade to `warn` / `-W`)**, and keep `pre_commit_gate.py` strictly for AI-specific behavioral failure modes (`MM`/`RM` partial staging, `skipped` fake-green tests, Frozen-Tree checks, `*_part1` splits, 0-line files, zero-definition forwarding shells, inline suppression additions, substantive-vs-mechanical batch size, and `gitleaks`/`lychee` hard enforcement).

---

## 0. Step-0 Self-Check & Mandatory Auto-Install Gate (`--verify-ready`)

Before modifying **any** business code, run:

```bash
python ~/.agents/skills/fullstack-workflow/scripts/scan_repo_context.py --root . --verify-ready
```

If `--verify-ready` exits `1`, **AI MUST auto-install every missing OSS tool and wire the missing config files below, then re-run `--verify-ready` until it exits `0`**:

- **System Binaries (Secrets, Offline Doc-Link Check & Git Hooks)**:
  ```bash
  # Windows (winget — non-interactive auto-install):
  winget install --id Gitleaks.Gitleaks -e --accept-source-agreements --accept-package-agreements
  winget install --id lycheeverse.lychee -e --accept-source-agreements --accept-package-agreements
  winget install --id EvilMartians.Lefthook -e --accept-source-agreements --accept-package-agreements
  # macOS (brew):
  brew install gitleaks lychee lefthook
  ```
- **Frontend / Node / Monorepo (`package.json` or nested `ui/app/package.json`)**:
  ```bash
  npm install -D @biomejs/biome oxlint knip dependency-cruiser @ls-lint/ls-lint jscpd @ast-grep/cli lefthook
  npx lefthook install
  ```
  *(Fallback if `gitleaks` binary cannot be installed in a locked container: `npm install -D @secretlint/cli @secretlint/secretlint-rule-preset-recommend`.)*
- **Python (whenever ANY `.py` file exists in repo — including `scripts/` or `deploy/`!)**:
  ```bash
  uv tool install ruff && uv tool install complexipy && uv tool install tach
  # (Or `python -m pip install ruff complexipy tach`)
  ```
- **Rust (`rustup` + `cargo-modules`)**:
  ```bash
  rustup component add clippy
  cargo binstall -y cargo-modules || cargo install cargo-modules --locked
  ```

---

## 1. Unified Staged-File Hard Hook Runner (`lefthook.yml` — Clean Every Touched File)

Runs whole-file hard checks (`error` / `-F`) on every staged file (`{staged_files}`). **No legacy exemptions on touched files**: if you touch a file with a 6-level nested monster function or dead export, refactor and clean it in the same commit rather than bypassing or downgrading the rule.

```yaml
# lefthook.yml (Install hook into .git/hooks/pre-commit: npx lefthook install)
pre-commit:
  parallel: true
  commands:
    ai-guard:
      run: python -c "import pathlib,subprocess,sys; s=pathlib.Path.home()/'.agents/skills/git-workflow/scripts/pre_commit_gate.py'; sys.exit(subprocess.call([sys.executable,str(s),'--root','.']))"
    secrets:
      run: gitleaks protect --staged --no-banner --redact
    dir-whitelist:
      run: npx --yes @ls-lint/ls-lint
    doc-links:
      glob: "**/*.md"
      run: lychee --offline --no-progress --include-fragments AGENTS.md README.md docs/
    ts-biome:
      glob: "**/*.{ts,tsx,js,jsx,mjs}"
      run: npx @biomejs/biome check --no-errors-on-unmatched {staged_files}
    ts-oxlint-nesting:
      glob: "**/*.{ts,tsx,js,jsx,mjs}"
      run: npx oxlint -c .oxlintrc.json {staged_files}
    ts-dag:
      glob: "**/*.{ts,tsx,js,jsx}"
      run: npx depcruise --config .dependency-cruiser.cjs src
    py-ruff:
      glob: "**/*.py"
      run: ruff check --config ruff.toml --ignore-noqa {staged_files}
    py-cognitive:
      glob: "**/*.py"
      run: complexipy --max-complexity-allowed 20 {staged_files}
    ast-rules:
      run: npx @ast-grep/cli scan --config sgconfig.yml
    clones:
      glob: "**/*.{rs,ts,tsx,js,jsx,py,go,css}"
      run: npx jscpd --config .jscpd.json --silent {staged_files}
```

---

## 2. Control-Flow Nesting Depth (`<=4`), Cognitive Complexity (`<=20`) & Compiler-Forbid Dead Code

**Core Calibration (Why We Do NOT Hard-Cap File `500L` or Function `150L`)**:
- Cohesive flat single-page forms/settings UIs (`600–800L` JSX) and flat serial DB transactions (`200–300L` sequential SQL steps with `?` early returns) have **low nesting (`1–2` levels) and low cognitive complexity (`<12`)**—splitting them mechanically destroys readability and wastes tokens.
- Therefore: **DO NOT enable hard function line-count caps (`too_many_lines` / `max-lines-per-function`) or 500-line file caps!** Hard-block strictly on **Control-Flow Nesting Depth (`<= 4`)** + **Cognitive Complexity (`<= 20`)**, while `pre_commit_gate.py` leaves files `<= 800L` 100% warning-free (`801–1200L` soft notice, `> 1200L` hard god-file cap).

### A. TypeScript / JavaScript — `biome.json` + `.oxlintrc.json` (Both Hard `"error"`)

`biome.json` (enforces Cognitive Complexity `<= 20`, bans barrel forwarding shells, bans `any`, zero function-line death cap):
```json
{
  "$schema": "https://biomejs.dev/schemas/2.0.0/schema.json",
  "formatter": { "enabled": false },
  "assist": { "enabled": false },
  "linter": {
    "enabled": true,
    "rules": {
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
  }
}
```

`.oxlintrc.json` (enforces Control-Flow Nesting Depth `max-depth <= 4`—ignores JSX tag nesting so rich UI pages are never false-flagged—plus React hooks safety):
```json
{
  "$schema": "./node_modules/oxlint/configuration_schema.json",
  "plugins": ["react", "typescript", "unicorn"],
  "rules": {
    "eslint/max-depth": ["error", { "max": 4 }],
    "react/exhaustive-deps": "error",
    "react/rules-of-hooks": "error"
  },
  "ignorePatterns": ["**/dist/**", "**/node_modules/**", "**/*.test.*", "**/*.spec.*"]
}
```

### B. Rust — `clippy.toml` + Compiler-Native `-F` (`Forbid` Overrides All `#[allow]`)

Place `clippy.toml` at Cargo workspace root:
```toml
# clippy.toml — Hard control-flow nesting & cognitive complexity (no artificial function line cap!)
excessive-nesting-threshold = 4
cognitive-complexity-threshold = 20
```

Run in local gate runner & CI using **`-F` (`forbid`, NOT `-D` or `-W`!)** so neither `#![allow(...)]` nor item-level `#[allow(...)]` can ever silence dead code or complexity violations:
```bash
cargo clippy --workspace --all-targets -- \
  -F dead_code \
  -F unused_imports \
  -F clippy::excessive_nesting \
  -F clippy::cognitive_complexity
```
*(Tip: Also declare `[workspace.lints.rust] dead_code = "forbid"` and `unused_imports = "forbid"` inside root `Cargo.toml` so plain `cargo check` enforces it automatically.)*

### C. Python — `ruff.toml` (`--ignore-noqa`) + `complexipy`
```toml
# ruff.toml — Whole-repo Python coverage (including scripts/ and deploy/!)
[lint]
select = ["E", "F", "C90", "PLR1702", "RUF100", "SIM"]

[lint.pylint]
max-nested-blocks = 4

[lint.mccabe]
max-complexity = 15
```
Run with **`--ignore-noqa`** so inline `# noqa: F401` comments cannot bypass dead-code or nesting gates:
```bash
ruff check --config ruff.toml --ignore-noqa .
complexipy --max-complexity-allowed 20 .
```

### D. Go — `.golangci.yml` (v2)
Enable `gocognit` (`min-complexity: 20`), `nestif` (`min-complexity: 4`), `unused`, and **`nolintlint`** (`allow-unused: false`, `require-explanation: true`, `require-specific: true`).

---

## 3. Symmetric Directory Whitelists & Compiler/AST Module DAG (Zero Hand-Written Graph Scripts)

### A. Whole-Repo Symmetric Top-Level Directory Whitelist — `.ls-lint.yml`
Lock **every** production source root symmetrically (never lock `service/src` while leaving `storage/src` or repo root unguarded!):

```yaml
# .ls-lint.yml — Enforces naming & symmetric directory hygiene across all layers
ls:
  frontend/src:
    .dir: kebab-case
    .ts: kebab-case | camelCase
    .tsx: PascalCase | kebab-case
  backend/service/src:
    .dir: snake_case
    .rs: snake_case
  backend/storage/src:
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
```

### B. Frontend Feature Isolation, Orphan Detection & Acyclic DAG — `.dependency-cruiser.cjs`
Replaces fragile hand-written regex boundary tests:
```javascript
/** @type {import('dependency-cruiser').IConfiguration} */
module.exports = {
  forbidden: [
    {
      name: "no-circular",
      severity: "error",
      from: {},
      to: { circular: true }
    },
    {
      name: "no-cross-feature-imports",
      severity: "error",
      from: { path: "^src/features/([^/]+)/" },
      to: { path: "^src/features/", pathNot: "^src/features/$1/" }
    },
    {
      name: "features-must-not-import-app",
      severity: "error",
      from: { path: "^src/features/" },
      to: { path: "^src/app/" }
    }
  ],
  options: { doNotFollow: { path: "node_modules" } }
};
```
Run: `npx depcruise --config .dependency-cruiser.cjs src`

### C. Rust Domain DAG — `cargo-modules`
Enforce compiler-semantic acyclic domain structure (tune `--max-depth` to domain module depth, e.g. `repos/<domain>` and `modules/<domain>`, so intra-domain parent/child `super::` splits remain natural while cross-domain 2-node/N-node cycles fail hard):
```bash
cargo modules dependencies --lib --acyclic --max-depth 2 --no-externs --no-sysroot
```

### D. Python Module Boundaries & DAG — `tach.toml`
Run `tach check` (`uv tool install tach`) on multi-module Python backends to enforce strict unidirectional domain imports and zero circular dependencies.

---

## 4. Whole-Repo Clone Detection, AST Rules, Dead Exports & Offline Doc Links

- **Token-Normalized Clone Detection (`.jscpd.json` — Whole-Repo Negative Scope)**:
  ```json
  {
    "threshold": 3,
    "minLines": 15,
    "minTokens": 80,
    "reporters": ["console"],
    "ignore": [
      "**/node_modules/**", "**/target/**", "**/dist/**", "**/.venv/**",
      "**/migrations/**", "**/locales/**", "**/i18n/**", "**/*.d.ts",
      "**/*.test.*", "**/*.spec.*", "**/tests/**", "**/*_tests.rs"
    ],
    "absolute": false
  }
  ```
  Run from repo root: `npx jscpd --config .jscpd.json .`
- **Cross-Language Architecture Rules (`sgconfig.yml` + `rules/ast-grep/`)**:
  Keep whole-repo negative-scope AST rules for stack-specific invariants (e.g., `no-sql-outside-repos.yml` blocking `sqlx::query*` outside `**/repos/**` and `**/db.rs`, or `no-raw-fetch-outside-transport.yml` blocking raw `fetch()` outside `services/transport.ts`).
- **TS/JS Dead Exports & Zero-Reference Decorative Shells (`knip.json`)**:
  ```json
  {
    "$schema": "https://unpkg.com/knip@5/schema.json",
    "entry": ["src/main.tsx", "src/index.tsx", "tests/**/*.test.{ts,tsx,js,mjs}"],
    "project": ["src/**/*.{ts,tsx,js,jsx}"],
    "ignore": ["src/locales/**"]
  }
  ```
  Run (MUST be default-on in local gate runner & CI): `npx knip --no-progress`
- **Offline Markdown, `AGENTS.md` & SSOT Link/Anchor Verification (`lychee`)**:
  Write **all** repository file references inside `AGENTS.md`, nested `**/AGENTS.md`, and `docs/**/*.md` as standard relative Markdown links (`[label](relative/path.rs)` or `[doc](stages/stage-1-ssot.md#section)`). Verify offline in milliseconds:
  ```bash
  lychee --offline --no-progress --include-fragments AGENTS.md "**/AGENTS.md" README.md "docs/**/*.md"
  ```
- **30-Day Git Churn Conflict Hotspots** (decide whether an `800–1200L` file actually needs splitting):
  - Bash/zsh: `git log --since="30 days ago" --no-merges --name-only --pretty=format: | sort | uniq -c | sort -rn | head -n 15`
  - PowerShell: `git log --since="30 days ago" --no-merges --name-only --pretty=format: | Where-Object { $_ } | Group-Object | Sort-Object Count -Descending | Select-Object -First 15 Count, Name`
