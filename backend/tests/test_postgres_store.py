"""Opt-in Postgres/Supabase integration test for PostgresStore.

Skipped unless ZEIN_TEST_DATABASE_URL is set. It creates a throwaway schema,
applies the real migration, exercises the Store contract, then drops the schema.

Example:
    $env:ZEIN_TEST_DATABASE_URL = "postgresql://.../postgres?sslmode=require"
    python -m pytest tests/test_postgres_store.py -q
"""

from __future__ import annotations

import os
import uuid
from pathlib import Path

import pytest

DSN = os.getenv("ZEIN_TEST_DATABASE_URL")

pytestmark = pytest.mark.skipif(
    not DSN,
    reason="Set ZEIN_TEST_DATABASE_URL to run Postgres integration tests",
)


@pytest.fixture()
def pg_store():
    from app.postgres_schema import apply_migrations, drop_schema
    from app.postgres_store import PostgresStore

    assert DSN is not None
    schema = f"zein_test_{uuid.uuid4().hex[:8]}"
    apply_migrations(DSN, schema=schema, reset=True)
    store = PostgresStore(DSN, schema=schema)
    try:
        yield store
    finally:
        store.close()
        drop_schema(DSN, schema)


def test_crud_and_find(pg_store):
    record = {
        "id": "src_1",
        "name": "Test source",
        "source_type": "institutional_demo",
        "status": "active",
        "is_synthetic": True,
    }
    assert pg_store.insert("data_sources", record) == record
    assert pg_store.get("data_sources", "src_1") == record
    assert pg_store.get("data_sources", "missing") is None
    assert pg_store.count("data_sources") == 1
    assert pg_store.find("data_sources", status="active") == [record]
    assert pg_store.find("data_sources", status="inactive") == []
    assert pg_store.find_one("data_sources", name="Test source") == record

    updated = pg_store.update("data_sources", "src_1", {"status": "inactive"})
    assert updated["status"] == "inactive"
    assert pg_store.find("data_sources", status="inactive")[0]["name"] == "Test source"

    assert pg_store.delete("data_sources", "src_1") is True
    assert pg_store.delete("data_sources", "src_1") is False
    assert pg_store.get("data_sources", "src_1") is None


def test_bulk_insert_and_audit(pg_store):
    rows = [
        {
            "id": f"u{i}",
            "email": f"u{i}@zein.test",
            "role": "analyst",
            "status": "active",
        }
        for i in range(3)
    ]
    assert pg_store.bulk_insert("users", rows) == 3
    assert pg_store.count("users") == 3
    assert pg_store.find_one("users", email="u1@zein.test")["role"] == "analyst"

    event = pg_store.audit("tester", "test.action", "user_account", "u1")
    assert event["id"].startswith("audit_")
    assert pg_store.count("audit_events", actor="tester") == 1


def _index_definition(store, index_name: str) -> str:
    with store.pool.connection() as conn:
        row = conn.execute(
            "select indexdef from pg_indexes "
            "where schemaname = current_schema() and indexname = %s",
            (index_name,),
        ).fetchone()
    assert row is not None, f"index {index_name} was not created"
    return row[0]


def test_observation_natural_key_is_unique(pg_store):
    base = {
        "indicator_code": "RAINFALL_MM",
        "geography_id": "ZM-LUSAKA-LUSAKA",
        "commodity_id": None,
        "market_id": None,
        "observation_period": "2025-01",
        "status_type": "actual",
        "unit_code": "MM",
        "value": 12.5,
    }
    assert "dataset_id" in _index_definition(pg_store, "ux_observation_natural_key")
    pg_store.insert("observations", {"id": "obs_a", "dataset_id": "DSET-A", **base})
    with pytest.raises(Exception):
        pg_store.insert("observations", {"id": "obs_b", "dataset_id": "DSET-A", **base})
    pg_store.insert("observations", {"id": "obs_c", "dataset_id": "DSET-B", **base})
    assert pg_store.count("observations") == 2
    assert (
        pg_store.find("observations", indicator_code="RAINFALL_MM")[0]["value"] == 12.5
    )


def test_followup_migration_rebuilds_legacy_index_without_data_loss(pg_store):
    from app.postgres_schema import MIGRATIONS_DIR, apply_migrations

    assert DSN is not None
    with pg_store.pool.connection() as conn:
        conn.execute("drop index ux_observation_natural_key")
        conn.execute(
            "create unique index ux_observation_natural_key on observations ("
            "indicator_code, coalesce(geography_id, ''), coalesce(commodity_id, ''), "
            "coalesce(market_id, ''), observation_period, status_type, unit_code)"
        )
    assert "dataset_id" not in _index_definition(pg_store, "ux_observation_natural_key")

    base = {
        "indicator_code": "RAINFALL_MM",
        "geography_id": "ZM-LUSAKA-LUSAKA",
        "commodity_id": None,
        "market_id": None,
        "observation_period": "2025-02",
        "status_type": "actual",
        "unit_code": "MM",
        "value": 18.0,
    }
    pg_store.insert(
        "observations", {"id": "obs_legacy", "dataset_id": "DSET-A", **base}
    )
    assert pg_store.count("observations") == 1

    apply_migrations(
        DSN,
        schema=pg_store.schema,
        sql_path=Path(MIGRATIONS_DIR) / "0002_observation_natural_key.sql",
    )

    assert "dataset_id" in _index_definition(pg_store, "ux_observation_natural_key")
    assert pg_store.count("observations") == 1
    assert pg_store.get("observations", "obs_legacy") is not None
    pg_store.insert("observations", {"id": "obs_scope", "dataset_id": "DSET-B", **base})
    assert pg_store.count("observations") == 2
    with pytest.raises(Exception):
        pg_store.insert(
            "observations", {"id": "obs_duplicate", "dataset_id": "DSET-B", **base}
        )
