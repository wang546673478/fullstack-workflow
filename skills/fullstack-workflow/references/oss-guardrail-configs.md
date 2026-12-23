# Best-in-Class OSS Guardrail Config Templates (不造轮子：开源社区门禁装配清单)

Never hand-write multi-language regex parsers, bracket counters, or `information_schema` SQL scripts. Assemble these battle-tested OSS tools per project stack and keep `pre_commit_gate.py` strictly for AI-specific failure modes (`MM`/`RM` partial staging, `skipped` fake-green tests, Frozen-Tree checks, `*_part1` splits, 0-line files & `<=4L` hollow shells, `#![allow(dead_code)]`, mega-batch warnings, `dev-docs/`).

---

## 0. Step-0 OSS Toolchain Readiness & Zero-Excuse Bootstrap

When `scan_repo_context.py` reports missing OSS tools before a refactor or feature phase, **install or wire them via package devDependencies / `npx` / `uvx` first—never fall back to writing custom regex tests**:

- **Frontend / Node / Monorepo (`package.json` or nested `ui/app/package.json`)**:
  ```bash
  npm install -D @biomejs/biome knip jscpd @ast-grep/cli lefthook
  npx lefthook install
  ```
- **Python (`uv` / `pipx`)**:
  ```bash
  uv tool install ruff && uv tool install complexipy && uv tool install lizard
  ```
- **Secrets & Git Hooks (Windows `winget` / macOS `brew`)**:
  ```bash
  # Windows:
  winget install EvilMartians.Lefthook Gitleaks.Gitleaks
  # macOS:
  brew install lefthook gitleaks ast-grep
  ```
- **Rust (`rustup` built-in)**:
  Place `clippy.toml` at the Cargo workspace root (e.g., `backend/clippy.toml`) and wire `cargo clippy --workspace --all-targets -- -D dead_code -W clippy::cognitive_complexity -W clippy::too_many_lines` (escalate `-W` to `-D` on newly touched crates once legacy debt is burned down).

---

## 1. Unified Staged-File Hook Runner (`lefthook.yml` — Clean as You Code)

Runs **only** on staged files (`{staged_files}`) so untouched legacy monoliths never block urgent commits while new/edited code stays clean. *(Alternative: `prek` for pure `.pre-commit-config.yaml` teams.)*

```yaml
# lefthook.yml (Install: winget/brew/npm install lefthook && lefthook install)
pre-commit:
  parallel: true
  commands:
    ai-guard:
      run: python ~/.agents/skills/git-workflow/scripts/pre_commit_gate.py --root .
    secrets:
      run: gitleaks protect --staged --no-banner --redact
    ts-biome:
      glob: "*.{ts,tsx,js,jsx}"
      run: npx @biomejs/biome check --no-errors-on-unmatched {staged_files}
    py-ruff:
      glob: "*.py"
      run: ruff check {staged_files}
    py-cognitive:
      glob: "*.py"
      run: complexipy --max-complexity-allowed 15 {staged_files}
    ast-rules:
      run: sg scan
    clones:
      run: npx --yes jscpd --config .jscpd.json --silent {staged_files}
```

---

## 2. Function Length, Nesting Depth & Cognitive Complexity (True AST / Compiler Accuracy)

### A. TypeScript / JavaScript — `biome.json` (Primary: Rust-native, single binary)
*(For legacy ESLint-only repos, use `eslint-plugin-sonarjs` v4+ `sonarjs/cognitive-complexity` + core `max-depth` / `max-lines-per-function`.)*

```json
{
  "$schema": "https://biomejs.dev/schemas/2.0.0/schema.json",
  "linter": {
    "enabled": true,
    "rules": {
      "complexity": {
        "noExcessiveCognitiveComplexity": {
          "level": "error",
          "options": { "maxAllowedComplexity": 15 }
        },
        "noExcessiveLinesPerFunction": {
          "level": "warn",
          "options": { "maxLines": 80, "skipBlankLines": true }
        }
      },
      "suspicious": {
        "noExplicitAny": "error"
      }
    }
  }
}
```

### B. Python — `ruff.toml` + `complexipy`
```toml
# ruff.toml (Install: pip/uv tool install ruff complexipy)
[lint]
select = ["E", "F", "C90", "PLR0912", "PLR0915", "SIM"]

[lint.mccabe]
max-complexity = 10

[lint.pylint]
max-branches = 10
max-statements = 50
```
Run Rust-native cognitive complexity check: `complexipy --max-complexity-allowed 15 src/`

### C. Rust — `clippy.toml`
```toml
# clippy.toml (Run: cargo clippy --all-targets -- -D clippy::cognitive_complexity -W clippy::too_many_lines)
cognitive-complexity-threshold = 15
too-many-lines-threshold = 80
```

### D. Go — `.golangci.yml` (v2)
Enable `gocognit` (`min-complexity: 15`), `nestif` (`min-complexity: 4`), and `funlen` (`lines: 80`).

### E. Multi-Language Zero-Config Fallback — `lizard`
```bash
# Quick one-shot complexity & length audit across 20+ languages (CCN <= 15, length <= 80)
lizard -l python -l rust -l typescript -C 15 -L 80 -w src/
```

---

## 3. Token-Normalized Full & Inner-Block Clone Detection (`.jscpd.json`)

`jscpd` v5+ (Rust-accelerated) catches renamed copy-paste functions AND extractable inner blocks across 150+ languages:

```json
{
  "threshold": 3,
  "minLines": 9,
  "minTokens": 45,
  "reporters": ["console", "json"],
  "ignore": [
    "**/node_modules/**", "**/target/**", "**/dist/**", "**/.venv/**",
    "**/migrations/**", "**/locales/**", "**/i18n/**", "**/*.d.ts",
    "**/*.test.*", "**/*.spec.*", "**/tests/**"
  ],
  "absolute": false
}
```
Run: `npx --yes jscpd --config .jscpd.json .`

---

## 4. Cross-Language Anti-Gaming & Architecture Rules (`ast-grep`)

Replaces brittle regex checks with true AST rules (never falsely flags comments or string literals):

```yaml
# sgconfig.yml
ruleDirs:
  - rules/ast-grep
```

Example `rules/ast-grep/no-allow-dead-code.yml`:
```yaml
id: no-crate-allow-dead-code
language: rust
severity: error
message: "Do not silence dead code with #![allow(dead_code)] — wire the module or delete dead shells."
rule:
  pattern: "#![allow(dead_code)]"
```

Example `rules/ast-grep/no-sql-outside-repos.yml`:
```yaml
id: no-sql-outside-repos
language: rust
severity: error
message: "Whole-repo negative-scope gate: keep sqlx queries inside repos/ and db.rs."
ignores:
  - "**/repos/**"
  - "**/db.rs"
  - "**/tests/**"
rule:
  pattern: sqlx::query!($$$)
```

---

## 5. Dead Exports, Secret Scanning, DB Schema & Git Hotspots

- **Dead code, 0-reference decorative shells & orphan files**:
  - **TS/JS (`knip.json` — catches 0-import `services/api/*.ts` & unwired `layouts/AppShell.tsx` exports)**:
    ```json
    {
      "$schema": "https://unpkg.com/knip@5/schema.json",
      "entry": ["src/main.tsx", "src/index.tsx", "tests/**/*.test.{ts,tsx,js,mjs}"],
      "project": ["src/**/*.{ts,tsx,js,jsx}"],
      "ignore": ["src/locales/**"]
    }
    ```
    Run: `npx --yes knip --no-progress` (must pass with 0 unused files / 0 dead skeleton exports before claiming any module wired).
  - **Rust**: `cargo clippy --workspace --all-targets -- -D dead_code -D unused_imports`.
  - **Python**: `ruff check --select F401,F841`.
- **Secret scanning (diff content, not just filenames)**:
  - `gitleaks protect --staged --redact` (staged diff) / `gitleaks detect --source . --redact` (full scan).
- **Read-only zero-row DB schema introspection** (replaces custom `information_schema` scripts):
  - **PostgreSQL**: `pg_dump --schema-only --no-owner --no-privileges "$DATABASE_URL"`
  - **MySQL**: `mysqldump --no-data --routines --triggers -h "$DB_HOST" -u "$DB_USER" -p "$DB_NAME"`
  - **SQLite**: `sqlite3 "file:app.db?mode=ro" ".schema"`
  - **Cross-DB AI Markdown docs + ER diagram**: `tbls doc "$DATABASE_URL" docs/db-schema/` or `atlas schema inspect -u "$DATABASE_URL"`
- **30-Day Git Churn Conflict Hotspots** (native Git, zero script needed):
  - Bash/zsh: `git log --since="30 days ago" --no-merges --name-only --pretty=format: | sort | uniq -c | sort -rn | head -n 15`
  - PowerShell: `git log --since="30 days ago" --no-merges --name-only --pretty=format: | Where-Object { $_ } | Group-Object | Sort-Object Count -Descending | Select-Object -First 15 Count, Name`
- **Fast LOC & Language Breakdown**: `scc .` (or `tokei .`)
- **Full-Repo AI Packing (when needed)**: `npx --yes repomix --style markdown` (respects `.gitignore` + Secretlint).
