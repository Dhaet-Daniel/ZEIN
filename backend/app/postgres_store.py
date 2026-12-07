"""PostgreSQL implementation of the ZEIN repository contract.

Designed for Supabase (or any PostgreSQL 13+) and intended as a drop-in
replacement for the JSON store: the public method surface is identical, so no
domain service, analytics module or API contract changes.

Storage shape
-------------
Each application table keeps the canonical record in a ``data jsonb`` column
(exactly the dict the services pass in) plus typed *generated* columns for the
fields used in filters/indexes and typed read views. This guarantees the API
contract is preserved exactly while still giving SQL a relational surface.

Connection
----------
Pass the Supabase connection string (Session pooler recommended for a long-lived
API) via ``ZEIN_DATABASE_URL`` and the schema via ``ZEIN_DB_SCHEMA`` (default
``zein``). ``search_path`` is set on every pooled connection.
"""

from __future__ import annotations

import re
from typing import Any, Iterable

from psycopg.types.json import Jsonb
from psycopg_pool import ConnectionPool

from app.store import TABLES, Store

_SCHEMA_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


def _check_schema(schema: str) -> str:
    if not _SCHEMA_RE.match(schema or ""):
        raise ValueError(
            f"Invalid PostgreSQL schema name {schema!r}; expected [A-Za-z_][A-Za-z0-9_]*"
        )
    return schema


class PostgresStore(Store):
    """Repository backed by PostgreSQL/Supabase.

    Subclasses :class:`app.store.Store` so existing dependency type hints remain
    valid, but overrides every persistence method and does not use the JSON
    in-memory structures.
    """

    def __init__(
        self,
        dsn: str,
        schema: str = "zein",
        *,
        pool_min: int = 1,
        pool_max: int = 10,
        connect_timeout: int = 15,
    ) -> None:
        if not dsn:
            raise ValueError("A PostgreSQL DSN (ZEIN_DATABASE_URL) is required")
        self.schema = _check_schema(schema)
        self.dsn = dsn
        self.pool = ConnectionPool(
            dsn,
            min_size=max(1, pool_min),
            max_size=max(pool_min, pool_max),
            timeout=connect_timeout,
            open=True,
            kwargs={"autocommit": True, "application_name": "zein-api"},
            configure=self._configure,
        )
        # Fail fast if the database/schema is unreachable or the migration has not run.
        self.pool.wait(timeout=connect_timeout)
        self._verify()

    def _configure(self, conn) -> None:
        conn.execute(f'set search_path to "{self.schema}"')

    def _verify(self) -> None:
        with self.pool.connection() as conn:
            missing = []
            for table in TABLES:
                row = conn.execute(
                    "select to_regclass(%s) is not null",
                    (f'"{self.schema}"."{table}"',),
                ).fetchone()
                if not row or not row[0]:
                    missing.append(table)
            if missing:
                raise RuntimeError(
                    f"PostgreSQL schema '{self.schema}' is missing tables: "
                    f"{', '.join(missing)}. Run scripts/init_postgres.py first."
                )

    # -- helpers ----------------------------------------------------------
    def _table(self, table: str) -> str:
        if table not in TABLES:
            raise KeyError(f"Unknown table {table!r}")
        return table

    @staticmethod
    def _record(row) -> dict[str, Any] | None:
        if row is None:
            return None
        value = row[0]
        return dict(value) if value is not None else None

    # -- lifecycle --------------------------------------------------------
    def close(self) -> None:
        self.pool.close()

    # -- reads ------------------------------------------------------------
    def get(self, table: str, record_id: str | None) -> dict[str, Any] | None:
        if not record_id:
            return None
        table = self._table(table)
        with self.pool.connection() as conn:
            row = conn.execute(
                f"select data from {table} where id = %s", (record_id,)
            ).fetchone()
        return self._record(row)

    def all(self, table: str) -> list[dict[str, Any]]:
        table = self._table(table)
        with self.pool.connection() as conn:
            rows = conn.execute(f"select data from {table} order by seq").fetchall()
        return [dict(row[0]) for row in rows]

    def find(self, table: str, **filters: Any) -> list[dict[str, Any]]:
        table = self._table(table)
        with self.pool.connection() as conn:
            if filters:
                rows = conn.execute(
                    f"select data from {table} where data @> %s order by seq",
                    (Jsonb(filters),),
                ).fetchall()
            else:
                rows = conn.execute(f"select data from {table} order by seq").fetchall()
        return [dict(row[0]) for row in rows]

    def find_one(self, table: str, **filters: Any) -> dict[str, Any] | None:
        table = self._table(table)
        with self.pool.connection() as conn:
            if filters:
                row = conn.execute(
                    f"select data from {table} where data @> %s order by seq limit 1",
                    (Jsonb(filters),),
                ).fetchone()
            else:
                row = conn.execute(
                    f"select data from {table} order by seq limit 1"
                ).fetchone()
        return self._record(row)

    def count(self, table: str, **filters: Any) -> int:
        table = self._table(table)
        with self.pool.connection() as conn:
            if filters:
                row = conn.execute(
                    f"select count(*) from {table} where data @> %s",
                    (Jsonb(filters),),
                ).fetchone()
            else:
                row = conn.execute(f"select count(*) from {table}").fetchone()
        return int(row[0]) if row else 0

    # -- writes -----------------------------------------------------------
    def insert(self, table: str, record: dict[str, Any]) -> dict[str, Any]:
        table = self._table(table)
        with self.pool.connection() as conn:
            conn.execute(
                f"insert into {table} (id, data) values (%s, %s) "
                "on conflict (id) do update set data = excluded.data",
                (record["id"], Jsonb(record)),
            )
        return record

    def upsert(self, table: str, record: dict[str, Any]) -> dict[str, Any]:
        return self.insert(table, record)

    def bulk_insert(self, table: str, records: Iterable[dict[str, Any]]) -> int:
        table = self._table(table)
        rows = [(record["id"], Jsonb(record)) for record in records]
        if not rows:
            return 0
        with self.pool.connection() as conn:
            with conn.transaction():
                with conn.cursor() as cur:
                    cur.executemany(
                        f"insert into {table} (id, data) values (%s, %s) "
                        "on conflict (id) do update set data = excluded.data",
                        rows,
                    )
        return len(rows)

    def update(
        self, table: str, record_id: str, patch: dict[str, Any]
    ) -> dict[str, Any] | None:
        table = self._table(table)
        with self.pool.connection() as conn:
            row = conn.execute(
                f"update {table} set data = data || %s where id = %s returning data",
                (Jsonb(patch), record_id),
            ).fetchone()
        return self._record(row)

    def delete(self, table: str, record_id: str) -> bool:
        table = self._table(table)
        with self.pool.connection() as conn:
            row = conn.execute(
                f"delete from {table} where id = %s returning id", (record_id,)
            ).fetchone()
        return row is not None

    def delete_many(self, table: str, record_ids: Iterable[str]) -> int:
        table = self._table(table)
        ids = list(dict.fromkeys(record_ids))
        if not ids:
            return 0
        with self.pool.connection() as conn:
            result = conn.execute(f"delete from {table} where id = any(%s)", (ids,))
        return int(result.rowcount or 0)

    # -- convenience ------------------------------------------------------
    def audit(
        self,
        actor: str,
        action: str,
        resource_type: str,
        resource_id: str | None,
        outcome: str = "success",
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        from app.utils import new_id, utc_now

        event = {
            "id": new_id("audit"),
            "actor": actor,
            "action": action,
            "resource_type": resource_type,
            "resource_id": resource_id,
            "outcome": outcome,
            "metadata": metadata or {},
            "created_at": utc_now(),
        }
        return self.insert("audit_events", event)
