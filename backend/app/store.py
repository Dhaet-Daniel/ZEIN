"""Repository abstraction + JSON-backed implementation.

IMPORTANT (database ownership)
------------------------------
The physical PostgreSQL schema is owned by a separate database workstream and
will be integrated later. This module defines the *repository contract* the
application depends on and ships a JSON-backed implementation so the MVP is
fully runnable today. To switch to PostgreSQL, implement ``Store``'s public
methods in a new class and return it from ``get_store``.

Records are plain dictionaries keyed by ``id`` within named tables. Keeping the
contract generic (insert/get/list/update/bulk_insert) means the DB workstream
can map these tables to the entity catalogue in the architecture document
without changing domain logic.
"""

from __future__ import annotations

import json
import os
import threading
import time
from pathlib import Path
from typing import Any, Iterable

from app.config import settings

TABLES: tuple[str, ...] = (
    "organizations",
    "users",
    "data_sources",
    "datasets",
    "dataset_versions",
    "ingestion_jobs",
    "quality_issues",
    "observations",
    "geographies",
    "commodities",
    "markets",
    "units",
    "indicators",
    "relationship_definitions",
    "relationship_evidence",
    "impact_evaluations",
    "model_definitions",
    "model_versions",
    "forecast_runs",
    "forecast_values",
    "model_evaluations",
    "insights",
    "recommendations",
    "alerts",
    "audit_events",
)


class Store:
    """A tiny, thread-safe, JSON-persisted repository.

    One instance is created per process. Writes are serialised with an RLock
    and flushed atomically to disk. This is deliberately simple: it is a stand
    -in for the PostgreSQL repository and lets the MVP demonstrate the full
    workflow without taking on the database workstream's scope.
    """

    def __init__(self, path: Path):
        self.path = path
        self._lock = threading.RLock()
        self._data: dict[str, dict[str, dict[str, Any]]] = {
            table: {} for table in TABLES
        }
        self._load()

    # -- persistence ------------------------------------------------------
    def _load(self) -> None:
        if not self.path.exists():
            return
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return
        for table in TABLES:
            records = raw.get(table, {})
            if isinstance(records, dict):
                self._data[table] = records
            elif isinstance(records, list):
                self._data[table] = {record.get("id"): record for record in records}

    def _save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(self._data, ensure_ascii=False, default=str)
        last_error: Exception | None = None
        # On Windows an atomic replace can transiently fail if a scanner or
        # another handle holds the destination. Retry with a unique temp file,
        # then fall back to a direct write.
        for attempt in range(6):
            tmp = self.path.with_name(f"{self.path.name}.{os.getpid()}.{attempt}.tmp")
            try:
                tmp.write_text(payload, encoding="utf-8")
                os.replace(tmp, self.path)
                return
            except PermissionError as exc:
                last_error = exc
                try:
                    tmp.unlink(missing_ok=True)
                except OSError:
                    pass
                time.sleep(0.05 * (attempt + 1))
        try:
            self.path.write_text(payload, encoding="utf-8")
        except PermissionError:
            raise last_error or PermissionError(
                f"Could not persist store at {self.path}"
            )

    # -- reads ------------------------------------------------------------
    def get(self, table: str, record_id: str | None) -> dict[str, Any] | None:
        if not record_id:
            return None
        with self._lock:
            record = self._data[table].get(record_id)
            return dict(record) if record is not None else None

    def all(self, table: str) -> list[dict[str, Any]]:
        with self._lock:
            return [dict(record) for record in self._data[table].values()]

    def find(self, table: str, **filters: Any) -> list[dict[str, Any]]:
        with self._lock:
            records = list(self._data[table].values())
        result = []
        for record in records:
            if all(record.get(key) == value for key, value in filters.items()):
                result.append(dict(record))
        return result

    def find_one(self, table: str, **filters: Any) -> dict[str, Any] | None:
        matches = self.find(table, **filters)
        return matches[0] if matches else None

    def count(self, table: str, **filters: Any) -> int:
        return len(self.find(table, **filters)) if filters else len(self._data[table])

    # -- writes -----------------------------------------------------------
    def insert(self, table: str, record: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            self._data[table][record["id"]] = record
            self._save()
        return record

    def upsert(self, table: str, record: dict[str, Any]) -> dict[str, Any]:
        return self.insert(table, record)

    def bulk_insert(self, table: str, records: Iterable[dict[str, Any]]) -> int:
        records = list(records)
        if not records:
            return 0
        with self._lock:
            for record in records:
                self._data[table][record["id"]] = record
            self._save()
        return len(records)

    def update(
        self, table: str, record_id: str, patch: dict[str, Any]
    ) -> dict[str, Any] | None:
        with self._lock:
            record = self._data[table].get(record_id)
            if record is None:
                return None
            record.update(patch)
            self._save()
            return dict(record)

    def delete(self, table: str, record_id: str) -> bool:
        with self._lock:
            if record_id in self._data[table]:
                del self._data[table][record_id]
                self._save()
                return True
        return False

    def delete_many(self, table: str, record_ids: Iterable[str]) -> int:
        """Delete several records in a single persistence write."""
        ids = list(dict.fromkeys(record_ids))
        if not ids:
            return 0
        with self._lock:
            deleted = 0
            for record_id in ids:
                if record_id in self._data[table]:
                    del self._data[table][record_id]
                    deleted += 1
            if deleted:
                self._save()
        return deleted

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


_store: Store | None = None


def get_store() -> Store:
    global _store
    if _store is None:
        if settings.store_backend == "postgres":
            from app.postgres_store import PostgresStore

            if not settings.database_url:
                raise RuntimeError(
                    "ZEIN_STORE=postgres requires ZEIN_DATABASE_URL to be set"
                )
            _store = PostgresStore(
                settings.database_url,
                schema=settings.db_schema,
                pool_min=settings.db_pool_min,
                pool_max=settings.db_pool_max,
            )
        elif settings.store_backend == "json":
            _store = Store(settings.store_path)
        else:
            raise RuntimeError(
                f"Unknown ZEIN_STORE={settings.store_backend!r}; use 'json' or 'postgres'"
            )
    return _store


def reset_store_for_tests(path: Path | None = None) -> Store:
    """Test helper: replace the process-wide store with a fresh instance."""
    global _store
    if _store is not None:
        close = getattr(_store, "close", None)
        if callable(close):
            close()
    if settings.store_backend == "postgres":
        from app.postgres_store import PostgresStore

        _store = PostgresStore(
            settings.database_url or "",
            schema=settings.db_schema,
            pool_min=settings.db_pool_min,
            pool_max=settings.db_pool_max,
        )
    else:
        _store = Store(path or settings.store_path)
    return _store
