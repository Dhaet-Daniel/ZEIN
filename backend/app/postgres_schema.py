"""Apply the ZEIN PostgreSQL schema to a database/schema.

Used by ``scripts/init_postgres.py`` and the opt-in Postgres integration test.
The migration SQL is intentionally unqualified; this module creates the target
schema and sets ``search_path`` before executing it.
"""

from __future__ import annotations

import re
from pathlib import Path

_SCHEMA_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
MIGRATIONS_DIR = Path(__file__).resolve().parents[2] / "db" / "migrations"
DEFAULT_SQL = MIGRATIONS_DIR / "0001_init.sql"


def default_migration_paths() -> list[Path]:
    """Ordered runner migrations, excluding the destructive Supabase reset script."""
    paths = sorted(
        path
        for path in MIGRATIONS_DIR.glob("[0-9][0-9][0-9][0-9]_*.sql")
        if not path.name.endswith("_supabase.sql")
    )
    return paths or [DEFAULT_SQL]


def _check_schema(schema: str) -> str:
    if not _SCHEMA_RE.match(schema or ""):
        raise ValueError(
            f"Invalid schema name {schema!r}; expected [A-Za-z_][A-Za-z0-9_]*"
        )
    return schema


def _split_statements(sql: str) -> list[str]:
    # Strip SQL line comments *before* splitting, otherwise a semicolon inside a
    # comment (e.g. "... reporting; views expose ...") breaks the split. The
    # migration contains no semicolons inside string literals or function bodies.
    cleaned_lines = []
    for line in sql.splitlines():
        comment_at = line.find("--")
        if comment_at >= 0:
            line = line[:comment_at]
        cleaned_lines.append(line)
    cleaned = "\n".join(cleaned_lines)
    return [chunk.strip() for chunk in cleaned.split(";") if chunk.strip()]


def apply_migrations(
    dsn: str,
    schema: str = "zein",
    *,
    sql_path: str | Path | None = None,
    reset: bool = False,
    connect_timeout: int = 20,
) -> list[str]:
    """Create the schema and apply the migration; returns base table names."""
    import psycopg

    if not dsn:
        raise ValueError("A PostgreSQL DSN is required")
    schema = _check_schema(schema)
    paths = [Path(sql_path)] if sql_path else default_migration_paths()
    migrations = []
    for path in paths:
        if not path.exists():
            raise FileNotFoundError(f"Migration SQL not found: {path}")
        migrations.append((path, _split_statements(path.read_text(encoding="utf-8"))))

    with psycopg.connect(
        dsn, connect_timeout=connect_timeout, autocommit=False
    ) as conn:
        with conn.cursor() as cur:
            if reset:
                cur.execute(f'drop schema if exists "{schema}" cascade')
            cur.execute(f'create schema if not exists "{schema}"')
            cur.execute(f'set search_path to "{schema}"')
            for _, statements in migrations:
                for statement in statements:
                    cur.execute(statement)
            cur.execute(
                "select table_name from information_schema.tables "
                "where table_schema = %s and table_type = 'BASE TABLE' "
                "order by table_name",
                (schema,),
            )
            tables = [row[0] for row in cur.fetchall()]
        conn.commit()
    return tables


def drop_schema(dsn: str, schema: str, *, connect_timeout: int = 20) -> None:
    import psycopg

    schema = _check_schema(schema)
    with psycopg.connect(dsn, connect_timeout=connect_timeout, autocommit=True) as conn:
        conn.execute(f'drop schema if exists "{schema}" cascade')
