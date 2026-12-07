"""Repository-level organisation/dataset scoping.

The plan requires access control at the data boundary, not only in the UI. A
``ScopedStore`` wraps the base repository and transparently limits the dataset-
bound tables (datasets, observations, ingestion jobs, versions, quality issues
and their sources) to the datasets the current user may access. Domain services
can therefore keep using the normal ``Store`` API without leaking other
organisations' restricted records.
"""

from __future__ import annotations

from typing import Any, Iterable

from fastapi import Depends

from app.security import accessible_datasets, get_current_user
from app.store import Store, get_store

_DATASET_BOUND = {
    "observations",
    "dataset_versions",
    "ingestion_jobs",
    "quality_issues",
}

_DERIVED_DATASET_BOUND = {
    "impact_evaluations",
    "recommendations",
    "forecast_runs",
}


class ScopedStore:
    """Read-scoped proxy over a Store for one authenticated user."""

    def __init__(
        self,
        base: Store,
        *,
        allowed_dataset_ids: set[str],
        allowed_source_ids: set[str],
    ) -> None:
        self.base = base
        self.allowed_dataset_ids = allowed_dataset_ids
        self.allowed_source_ids = allowed_source_ids

    def _visible(self, table: str, record: dict[str, Any]) -> bool:
        if table == "datasets":
            return record.get("id") in self.allowed_dataset_ids
        if table in _DATASET_BOUND:
            return record.get("dataset_id") in self.allowed_dataset_ids
        if table in _DERIVED_DATASET_BOUND:
            dataset_ids = {
                str(dataset_id)
                for dataset_id in (record.get("dataset_ids") or [])
                if dataset_id
            }
            return bool(dataset_ids and dataset_ids <= self.allowed_dataset_ids)
        if table == "data_sources":
            return record.get("id") in self.allowed_source_ids
        return True

    def _scope(
        self, table: str, records: Iterable[dict[str, Any]]
    ) -> list[dict[str, Any]]:
        return [dict(record) for record in records if self._visible(table, record)]

    # -- reads ------------------------------------------------------------
    def get(self, table: str, record_id: str | None) -> dict[str, Any] | None:
        record = self.base.get(table, record_id)
        if record is None:
            return None
        return dict(record) if self._visible(table, record) else None

    def all(self, table: str) -> list[dict[str, Any]]:
        return self._scope(table, self.base.all(table))

    def find(self, table: str, **filters: Any) -> list[dict[str, Any]]:
        return self._scope(table, self.base.find(table, **filters))

    def find_one(self, table: str, **filters: Any) -> dict[str, Any] | None:
        rows = self.find(table, **filters)
        return rows[0] if rows else None

    def count(self, table: str, **filters: Any) -> int:
        if filters:
            return len(self.find(table, **filters))
        return len(self.all(table))

    # -- writes (derived outputs / audit pass through) --------------------
    def insert(self, table: str, record: dict[str, Any]) -> dict[str, Any]:
        return self.base.insert(table, record)

    def upsert(self, table: str, record: dict[str, Any]) -> dict[str, Any]:
        return self.base.upsert(table, record)

    def bulk_insert(self, table: str, records: Iterable[dict[str, Any]]) -> int:
        return self.base.bulk_insert(table, records)

    def update(
        self, table: str, record_id: str, patch: dict[str, Any]
    ) -> dict[str, Any] | None:
        return self.base.update(table, record_id, patch)

    def delete(self, table: str, record_id: str) -> bool:
        return self.base.delete(table, record_id)

    def delete_many(self, table: str, record_ids: Iterable[str]) -> int:
        return self.base.delete_many(table, record_ids)

    def audit(
        self,
        actor: str,
        action: str,
        resource_type: str,
        resource_id: str | None,
        outcome: str = "success",
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        return self.base.audit(
            actor, action, resource_type, resource_id, outcome, metadata
        )


def build_scoped_store(base: Store, user: dict) -> ScopedStore:
    allowed = accessible_datasets(base, user, action="derived")
    dataset_ids = {dataset["id"] for dataset in allowed}
    source_ids: set[str] = set()
    for dataset in allowed:
        source_id = dataset.get("source_id")
        if source_id:
            source_ids.add(source_id)
    org = user.get("organization_code")
    if org:
        for source in base.all("data_sources"):
            if source.get("organization_code") == org and source.get("id"):
                source_ids.add(source["id"])
    return ScopedStore(
        base,
        allowed_dataset_ids=dataset_ids,
        allowed_source_ids=source_ids,
    )


def get_scoped_store(
    store: Store = Depends(get_store), user: dict = Depends(get_current_user)
) -> ScopedStore:
    """FastAPI dependency: the current user's read-scoped repository."""
    return build_scoped_store(store, user)
