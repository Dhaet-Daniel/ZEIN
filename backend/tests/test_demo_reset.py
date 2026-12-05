"""Priority-8: isolated, repeatable demo reset."""

from __future__ import annotations

import uuid

from app.demo import demo_dataset_ids
from app.modules.governance import service
from app.store import get_store


def _seed_non_demo_dataset(store) -> tuple[dict, dict]:
    suffix = uuid.uuid4().hex[:8].upper()
    source = service.register_source(
        store,
        "test:reset",
        {
            "id": f"SRC-NONDEMO-{suffix}",
            "name": "Institutional source (non-demo)",
            "provider": "scope test",
            "organization_code": "ORG-MOA",
            "source_type": "institutional",
            "classification": "internal",
            "is_synthetic": False,
        },
    )
    dataset = service.register_dataset(
        store,
        "test:reset",
        {
            "id": f"DSET-NONDEMO-{suffix}",
            "name": "Institutional dataset (non-demo)",
            "description": "must survive demo reset",
            "source_id": source["id"],
            "schema_type": "rainfall",
            "domain": "farmchain",
            "classification": "internal",
        },
    )
    observation = {
        "id": f"obs_{uuid.uuid4().hex[:12]}",
        "indicator_code": "RAINFALL_MM",
        "indicator_name": "Rainfall",
        "domain": "farmchain",
        "geography_id": "ZM-LUSAKA-LUSAKA",
        "geography_name": "Lusaka",
        "province_code": "ZM-LUSAKA",
        "commodity_id": None,
        "market_id": None,
        "observation_period": "2019-01",
        "observed_from": "2019-01-01",
        "observed_to": "2019-01-31",
        "value": 1.23,
        "unit_code": "MM",
        "status_type": "actual",
        "quality_status": "accepted",
        "source_id": source["id"],
        "dataset_id": dataset["id"],
        "dataset_version_id": "dver_nondemo",
        "ingestion_job_id": "job_nondemo",
        "access_classification": "internal",
        "attributes": {},
        "lineage": {"source_row": {}, "transformations": []},
        "created_at": "2026-12-04T00:00:00Z",
        "ingested_at": "2026-12-04T00:00:00Z",
    }
    store.insert("observations", observation)
    return dataset, observation


def test_reset_is_admin_only(client, analyst_headers):
    response = client.post("/api/v1/demo/reset", headers=analyst_headers)
    assert response.status_code == 403


def test_reset_isolated_and_repeatable(client, admin_headers):
    store = get_store()
    non_demo_dataset, non_demo_observation = _seed_non_demo_dataset(store)
    before = {
        table: store.count(table)
        for table in (
            "users",
            "organizations",
            "indicators",
            "units",
            "relationship_definitions",
            "model_definitions",
        )
    }

    demo_ids = demo_dataset_ids(store)

    for attempt in range(3):
        response = client.post("/api/v1/demo/reset", headers=admin_headers)
        assert response.status_code == 200, response.text
        payload = response.json()
        assert payload["ok"] is True
        assert payload["reloaded"]["observations"] >= 8372

        demo_observations = [
            obs for obs in store.all("observations") if obs["dataset_id"] in demo_ids
        ]
        assert len(demo_observations) == 8372, (
            f"reset {attempt + 1} duplicated demo data"
        )
        assert store.get("observations", non_demo_observation["id"]) is not None
        assert store.get("datasets", non_demo_dataset["id"]) is not None

        after = {
            table: store.count(table)
            for table in (
                "users",
                "organizations",
                "indicators",
                "units",
                "relationship_definitions",
                "model_definitions",
            )
        }
        assert after == before, "demo reset changed non-demo reference data"

    resets = store.find("audit_events", action="demo.reset")
    assert len(resets) >= 3
