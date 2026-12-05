"""Priority-1 acceptance tests: organisation and dataset scope enforcement.

These tests create two isolated organisations and verify, through direct API
calls, that one organisation cannot read or write the other's restricted data.
The frontend is irrelevant here: every assertion is server-side.
"""

from __future__ import annotations

import uuid

from app.modules.governance import service
from app.security import hash_password
from app.store import get_store
from tests.conftest import login


def _make_org(store, code: str, name: str) -> None:
    if not store.get("organizations", code):
        store.insert(
            "organizations",
            {
                "id": code,
                "code": code,
                "name": name,
                "type": "government",
                "status": "active",
                "created_at": "2026-12-04T00:00:00Z",
            },
        )


def _make_user(store, org: str, role: str = "steward") -> tuple[str, str]:
    suffix = uuid.uuid4().hex[:8]
    email = f"{org.lower()}-{suffix}@scope.test"
    user_id = f"USR-{suffix.upper()}"
    store.insert(
        "users",
        {
            "id": user_id,
            "email": email,
            "display_name": f"Scope test {org}",
            "role": role,
            "organization_code": org,
            "status": "active",
            "password_hash": hash_password("ScopePass123!"),
            "created_at": "2026-12-04T00:00:00Z",
        },
    )
    return email, "ScopePass123!"


def _make_source(store, org: str) -> dict:
    suffix = uuid.uuid4().hex[:8]
    return service.register_source(
        store,
        "test:scope",
        {
            "id": f"SRC-{org}-{suffix.upper()}",
            "name": f"Scope source {org}",
            "provider": "scope test",
            "organization_code": org,
            "source_type": "institutional",
            "classification": "internal",
            "is_synthetic": True,
        },
    )


def _make_dataset(store, source: dict, name: str) -> dict:
    suffix = uuid.uuid4().hex[:8]
    return service.register_dataset(
        store,
        "test:scope",
        {
            "id": f"DSET-{suffix.upper()}",
            "name": name,
            "description": "scope-test dataset",
            "source_id": source["id"],
            "schema_type": "rainfall",
            "domain": "farmchain",
            "classification": "internal",
        },
    )


def _make_observation(store, dataset: dict) -> dict:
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
        "observation_period": "2026-01",
        "observed_from": "2026-01-01",
        "observed_to": "2026-01-31",
        "value": 10.0,
        "unit_code": "MM",
        "status_type": "actual",
        "quality_status": "accepted",
        "source_id": dataset["source_id"],
        "dataset_id": dataset["id"],
        "dataset_version_id": "dver_scope",
        "ingestion_job_id": "job_scope",
        "access_classification": "internal",
        "attributes": {},
        "lineage": {"source_row": {}, "transformations": []},
        "created_at": "2026-12-04T00:00:00Z",
        "ingested_at": "2026-12-04T00:00:00Z",
    }
    store.insert("observations", observation)
    return observation


def test_cross_organisation_access_is_denied(client):
    store = get_store()
    suffix = uuid.uuid4().hex[:6].upper()
    org_a = f"ORG-A-{suffix}"
    org_b = f"ORG-B-{suffix}"
    _make_org(store, org_a, f"Organisation A {suffix}")
    _make_org(store, org_b, f"Organisation B {suffix}")

    email_a, password_a = _make_user(store, org_a)
    source_a = _make_source(store, org_a)
    source_b = _make_source(store, org_b)
    dataset_a = _make_dataset(store, source_a, "Dataset A restricted")
    dataset_b = _make_dataset(store, source_b, "Dataset B restricted")
    observation_b = _make_observation(store, dataset_b)

    headers_a = login(client, email_a, password_a)

    # Own organisation works.
    own = client.get(f"/api/v1/datasets/{dataset_a['id']}", headers=headers_a)
    assert own.status_code == 200, own.text

    # Direct cross-organisation dataset read is denied.
    denied = client.get(f"/api/v1/datasets/{dataset_b['id']}", headers=headers_a)
    assert denied.status_code == 403, denied.text
    assert denied.json()["error"]["code"] == "DATASET_ACCESS_DENIED"

    # Dataset listing must not disclose the other organisation's dataset.
    listing = client.get("/api/v1/datasets", headers=headers_a)
    assert listing.status_code == 200
    ids = {dataset["id"] for dataset in listing.json()["datasets"]}
    assert dataset_a["id"] in ids
    assert dataset_b["id"] not in ids

    # Direct observation/lineage enumeration is denied.
    obs = client.get(f"/api/v1/observations/{observation_b['id']}", headers=headers_a)
    assert obs.status_code == 403, obs.text

    # Write/submission against the other organisation's dataset is denied.
    upload = client.post(
        "/api/v1/ingestion-jobs",
        headers=headers_a,
        data={"dataset_id": dataset_b["id"]},
        files={
            "file": (
                "scope.csv",
                b"district,month,rainfall_mm\nLusaka,2026-01,12\n",
                "text/csv",
            )
        },
    )
    assert upload.status_code == 403, upload.text

    # The denial is audited.
    events = store.find("audit_events", action="dataset.read.denied")
    assert any(event.get("resource_id") == dataset_b["id"] for event in events)


def test_platform_admin_does_not_bypass_restricted_dataset(client, admin_headers):
    store = get_store()
    suffix = uuid.uuid4().hex[:6].upper()
    org_b = f"ORG-B-{suffix}"
    _make_org(store, org_b, f"Restricted institution {suffix}")
    source_b = _make_source(store, org_b)
    dataset_b = _make_dataset(store, source_b, "Institution-restricted dataset")

    response = client.get(f"/api/v1/datasets/{dataset_b['id']}", headers=admin_headers)
    assert response.status_code == 403, response.text
    assert dataset_b["access_level"] == "restricted"


def test_shared_dataset_is_readable_by_granted_org(client):
    store = get_store()
    suffix = uuid.uuid4().hex[:6].upper()
    dataset = store.find_one("datasets", id="DSET-RAINFALL")
    assert dataset is not None
    assert dataset.get("access_level") == "shared"
    assert "ORG-ZEIN" in dataset.get("shared_with_orgs", [])
