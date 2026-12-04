"""Apply the ZEIN PostgreSQL schema to a database/schema.

Used by ``scripts/init_postgres.py`` and the opt-in Postgres integration test.
The migration SQL is intentionally unqualified; this module creates the target
schema and sets ``search_path`` before executing it.
"""

from __future__ import annotations

import re
from pathlib import Path

_SCHEMA_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
DEFAULT_SQL = (
    Path(__file__).resolve().parents[2] / "db" / "migrations" / "0001_init.sql"
)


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
    path = Path(sql_path) if sql_path else DEFAULT_SQL
    if not path.exists():
        raise FileNotFoundError(f"Migration SQL not found: {path}")

    sql = path.read_text(encoding="utf-8")
    statements = _split_statements(sql)

    with psycopg.connect(
        dsn, connect_timeout=connect_timeout, autocommit=False
    ) as conn:
        with conn.cursor() as cur:
            if reset:
                cur.execute(f'drop schema if exists "{schema}" cascade')
            cur.execute(f'create schema if not exists "{schema}"')
            cur.execute(f'set search_path to "{schema}"')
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
