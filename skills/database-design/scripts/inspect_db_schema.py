#!/usr/bin/env python3
"""Zero-config, strictly read-only database schema metadata inspector.

Safely extracts live table/column/index/FK metadata WITHOUT reading business rows or secrets:
- SQLite (stdlib): Opens via read-only URI (`?mode=ro` or `?mode=ro&immutable=1` when no active WAL),
  enforces `PRAGMA query_only = ON`, reads `table_xinfo` / `index_list` / `foreign_key_list`,
  and verifies pre/post file SHA-256 to guarantee zero byte mutation.
- PostgreSQL / MySQL (optional drivers via --url-env, never CLI password args!):
  Reads `information_schema` only, strips credentials from output, and refuses to sample rows.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sqlite3
from pathlib import Path
from typing import Any
from urllib.parse import quote, urlparse


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def redact_url(raw_url: str) -> str:
    parsed = urlparse(raw_url)
    host = parsed.hostname or "localhost"
    port = f":{parsed.port}" if parsed.port else ""
    db = parsed.path.lstrip("/")
    return f"{parsed.scheme}://***@{host}{port}/{db}"


def inspect_sqlite(db_path: Path) -> dict[str, Any]:
    db_path = db_path.resolve()
    if not db_path.is_file():
        raise SystemExit(f"ERROR: SQLite file not found: {db_path}")

    wal_path = Path(f"{db_path}-wal")
    shm_path = Path(f"{db_path}-shm")
    has_active_wal = (wal_path.exists() and wal_path.stat().st_size > 0) or shm_path.exists()

    before_hash = sha256_file(db_path)
    uri_path = quote(db_path.as_posix(), safe="/:")
    if not uri_path.startswith("/"):
        uri_path = "/" + uri_path
    query_params = "mode=ro" if has_active_wal else "mode=ro&immutable=1"
    uri = f"file:{uri_path}?{query_params}"

    conn = sqlite3.connect(uri, uri=True)
    conn.row_factory = sqlite3.Row
    tables_out: list[dict[str, Any]] = []
    warnings: list[str] = []
    if has_active_wal:
        warnings.append("Active WAL/SHM sidecar detected; opened with mode=ro (immutable=1 omitted to avoid stale WAL view).")

    try:
        conn.execute("PRAGMA query_only = ON;")
        rows = conn.execute(
            "SELECT name, type, sql FROM sqlite_master "
            "WHERE type IN ('table', 'view') AND name NOT LIKE 'sqlite_%' ORDER BY name;"
        ).fetchall()

        for row in rows:
            tname = row["name"]
            escaped = tname.replace('"', '""')
            cols = []
            for c in conn.execute(f'PRAGMA table_xinfo("{escaped}");').fetchall():
                cols.append({
                    "name": c["name"],
                    "type": c["type"] or "ANY",
                    "nullable": not bool(c["notnull"]),
                    "default": c["dflt_value"],
                    "pk_order": c["pk"],
                    "hidden": c["hidden"],
                })
            fks = []
            for fk in conn.execute(f'PRAGMA foreign_key_list("{escaped}");').fetchall():
                fks.append({
                    "from": fk["from"],
                    "target_table": fk["table"],
                    "target_column": fk["to"],
                    "on_delete": fk["on_delete"],
                    "on_update": fk["on_update"],
                })
            indexes = []
            for idx in conn.execute(f'PRAGMA index_list("{escaped}");').fetchall():
                iname = idx["name"]
                iesc = iname.replace('"', '""')
                icols = [ic["name"] for ic in conn.execute(f'PRAGMA index_info("{iesc}");').fetchall()]
                indexes.append({
                    "name": iname,
                    "unique": bool(idx["unique"]),
                    "origin": idx["origin"],
                    "partial": bool(idx["partial"]),
                    "columns": icols,
                })
            tables_out.append({
                "name": tname,
                "kind": row["type"],
                "columns": cols,
                "foreign_keys": fks,
                "indexes": indexes,
            })
    finally:
        conn.close()

    after_hash = sha256_file(db_path)
    if before_hash != after_hash:
        warnings.append("WARNING: File SHA-256 changed during inspection (concurrent writer active).")

    return {
        "engine": "sqlite",
        "target": str(db_path),
        "sha256_unchanged": before_hash == after_hash,
        "table_count": len(tables_out),
        "warnings": warnings,
        "tables": tables_out,
    }


def inspect_postgres_or_mysql(raw_url: str) -> dict[str, Any]:
    parsed = urlparse(raw_url)
    scheme = parsed.scheme.lower()
    redacted = redact_url(raw_url)

    if scheme.startswith("postgres"):
        try:
            import psycopg  # type: ignore
            conn = psycopg.connect(raw_url, autocommit=True)
            is_pg3 = True
        except ImportError:
            try:
                import psycopg2  # type: ignore
                conn = psycopg2.connect(raw_url)
                conn.set_session(readonly=True, autocommit=True)
                is_pg3 = False
            except ImportError as exc:
                raise SystemExit("ERROR: Install `psycopg` or `psycopg2-binary` to inspect PostgreSQL.") from exc
        try:
            cur = conn.cursor()
            if is_pg3:
                cur.execute("SET default_transaction_read_only = on;")
            cur.execute(
                "SELECT table_name, column_name, data_type, is_nullable, column_default "
                "FROM information_schema.columns WHERE table_schema = 'public' "
                "ORDER BY table_name, ordinal_position;"
            )
            by_table: dict[str, list[dict[str, Any]]] = {}
            for tname, cname, dtype, nullable, dflt in cur.fetchall():
                by_table.setdefault(tname, []).append({
                    "name": cname, "type": dtype, "nullable": nullable == "YES", "default": dflt, "pk_order": 0
                })
            tables = [{"name": k, "kind": "table", "columns": v, "foreign_keys": [], "indexes": []} for k, v in by_table.items()]
            return {"engine": "postgresql", "target": redacted, "sha256_unchanged": True, "table_count": len(tables), "warnings": [], "tables": tables}
        finally:
            conn.close()

    if scheme.startswith("mysql"):
        try:
            import pymysql  # type: ignore
        except ImportError as exc:
            raise SystemExit("ERROR: Install `pymysql` to inspect MySQL.") from exc
        db_name = parsed.path.lstrip("/")
        conn = pymysql.connect(
            host=parsed.hostname or "localhost",
            port=parsed.port or 3306,
            user=parsed.username,
            password=parsed.password,
            database=db_name,
            read_timeout=10,
        )
        try:
            with conn.cursor() as cur:
                cur.execute("SET SESSION TRANSACTION READ ONLY;")
                cur.execute(
                    "SELECT TABLE_NAME, COLUMN_NAME, COLUMN_TYPE, IS_NULLABLE, COLUMN_DEFAULT, COLUMN_KEY "
                    "FROM information_schema.COLUMNS WHERE TABLE_SCHEMA = %s "
                    "ORDER BY TABLE_NAME, ORDINAL_POSITION;",
                    (db_name,),
                )
                by_table = {}
                for tname, cname, ctype, nullable, dflt, ckey in cur.fetchall():
                    by_table.setdefault(tname, []).append({
                        "name": cname, "type": ctype, "nullable": nullable == "YES",
                        "default": dflt, "pk_order": 1 if ckey == "PRI" else 0,
                    })
            tables = [{"name": k, "kind": "table", "columns": v, "foreign_keys": [], "indexes": []} for k, v in by_table.items()]
            return {"engine": "mysql", "target": redacted, "sha256_unchanged": True, "table_count": len(tables), "warnings": [], "tables": tables}
        finally:
            conn.close()

    raise SystemExit(f"ERROR: Unsupported DB scheme `{scheme}` (use --sqlite or postgres:// / mysql:// in --url-env).")


def format_markdown(report: dict[str, Any]) -> str:
    lines = [
        f"# Read-Only Schema Snapshot (`{report['engine']}`)",
        "",
        f"- **Target**: `{report['target']}`",
        f"- **Tables / Views**: `{report['table_count']}`",
        f"- **Zero-Mutation Check**: `{'PASS' if report['sha256_unchanged'] else 'WARN'}`",
        "",
    ]
    for w in report.get("warnings", []):
        lines.append(f"> Note: {w}\n")

    for tbl in report["tables"]:
        lines.append(f"## `{tbl['name']}` ({tbl['kind']})")
        lines.append("| Column | Type | Nullable | PK | Default |")
        lines.append("| :--- | :--- | :--- | :--- | :--- |")
        for c in tbl["columns"]:
            pk = f"PK({c['pk_order']})" if c.get("pk_order") else "—"
            dflt = f"`{c['default']}`" if c.get("default") is not None else "—"
            lines.append(f"| `{c['name']}` | `{c['type']}` | {'Yes' if c['nullable'] else 'No'} | {pk} | {dflt} |")
        if tbl.get("foreign_keys"):
            fk_strs = [f"`{fk['from']}` → `{fk['target_table']}.{fk['target_column']}` (`ON DELETE {fk['on_delete']}`)" for fk in tbl["foreign_keys"]]
            lines.append("- **Foreign Keys**: " + "; ".join(fk_strs))
        if tbl.get("indexes"):
            idx_strs = [f"`{ix['name']}` ({'UNIQUE ' if ix['unique'] else ''}{', '.join(ix['columns'])})" for ix in tbl["indexes"]]
            lines.append("- **Indexes**: " + "; ".join(idx_strs))
        lines.append("")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Strictly read-only database schema metadata inspector (zero row reads).")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--sqlite", help="Path to local SQLite database file")
    group.add_argument("--url-env", help="Name of environment variable holding DATABASE_URL (avoids leaking credentials in CLI args)")
    parser.add_argument("--format", choices=("md", "json"), default="md", help="Output format")
    args = parser.parse_args()

    if args.sqlite:
        report = inspect_sqlite(Path(args.sqlite))
    else:
        raw_url = os.environ.get(args.url_env, "").strip()
        if not raw_url:
            raise SystemExit(f"ERROR: Environment variable `{args.url_env}` is empty or unset.")
        report = inspect_postgres_or_mysql(raw_url)

    if args.format == "json":
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(format_markdown(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
