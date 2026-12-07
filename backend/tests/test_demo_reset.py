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


def _seed_demo_derived_records(store, demo_ids: set[str]) -> tuple[str, str]:
    demo_impact_id = "CHAIN-DEMO-SCOPE-TEST"
    demo_recommendation_id = "REC-DIST-DEMO-SCOPE-TEST"
    scope = sorted(demo_ids)
    store.insert(
        "impact_evaluations",
        {
            "id": demo_impact_id,
            "commodity_id": "TEST",
            "dataset_ids": scope,
            "demo_scope": True,
        },
    )
    store.insert(
        "recommendations",
        {
            "id": demo_recommendation_id,
            "commodity_id": "TEST",
            "dataset_ids": scope,
        },
    )
    return demo_impact_id, demo_recommendation_id


def _seed_non_demo_derived_records(
    store, non_demo_dataset: dict
) -> tuple[list[str], list[str]]:
    suffix = uuid.uuid4().hex[:8].upper()
    non_demo_ids = [
        f"CHAIN-NONDEMO-SCOPE-{suffix}",
        f"REC-DIST-NONDEMO-SCOPE-{suffix}",
    ]
    legacy_ids = [
        f"CHAIN-RAIN-PROD-AVAIL-PRICE-LEGACY-{suffix}",
        f"REC-DIST-LEGACY-{suffix}",
    ]
    for table, record_id in zip(
        ("impact_evaluations", "recommendations"), non_demo_ids, strict=True
    ):
        store.insert(
            table,
            {
                "id": record_id,
                "commodity_id": "TEST",
                "dataset_ids": [non_demo_dataset["id"]],
                "demo_scope": False,
            },
        )
    for table, record_id in zip(
        ("impact_evaluations", "recommendations"), legacy_ids, strict=True
    ):
        store.insert(table, {"id": record_id, "commodity_id": "TEST"})
    return non_demo_ids, legacy_ids


def test_reset_is_admin_only(client, analyst_headers):
    response = client.post("/api/v1/demo/reset", headers=analyst_headers)
    assert response.status_code == 403


def test_reset_isolated_and_repeatable(client, admin_headers):
    store = get_store()
    non_demo_dataset, non_demo_observation = _seed_non_demo_dataset(store)
    non_demo_derived_ids, legacy_derived_ids = _seed_non_demo_derived_records(
        store, non_demo_dataset
    )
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
    audit_ids_before = {event["id"] for event in store.all("audit_events")}

    demo_ids = demo_dataset_ids(store)

    for attempt in range(3):
        demo_impact_id, demo_recommendation_id = _seed_demo_derived_records(
            store, demo_ids
        )
        response = client.post("/api/v1/demo/reset", headers=admin_headers)
        assert response.status_code == 200, response.text
        payload = response.json()
        assert payload["ok"] is True
        assert payload["reloaded"]["observations"] >= 8372
        assert payload["cleared"]["derived_records"] >= 2

        demo_observations = [
            obs for obs in store.all("observations") if obs["dataset_id"] in demo_ids
        ]
        assert len(demo_observations) == 8372, (
            f"reset {attempt + 1} duplicated demo data"
        )
        assert store.get("observations", non_demo_observation["id"]) is not None
        assert store.get("datasets", non_demo_dataset["id"]) is not None

        assert store.get("impact_evaluations", demo_impact_id) is None
        assert store.get("recommendations", demo_recommendation_id) is None
        for record_id in non_demo_derived_ids + legacy_derived_ids:
            table = (
                "impact_evaluations"
                if record_id.startswith("CHAIN-")
                else "recommendations"
            )
            assert store.get(table, record_id) is not None, (
                f"reset {attempt + 1} deleted non-demo record {record_id}"
            )

        current_audit_ids = {event["id"] for event in store.all("audit_events")}
        assert audit_ids_before <= current_audit_ids, (
            "demo reset deleted prior audit history"
        )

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
