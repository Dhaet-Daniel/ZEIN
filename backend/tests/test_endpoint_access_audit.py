"""Stage 2 executable access-control audit for every API endpoint."""

from __future__ import annotations

import uuid

import pytest

from app.modules.governance import service
from app.security import hash_password
from app.store import get_store
from tests.conftest import login

API = "/api/v1"

PUBLIC_ROUTES = {
    ("GET", "/"),
    ("GET", "/health"),
    ("POST", f"{API}/auth/login"),
    ("GET", f"{API}/auth/demo-accounts"),
}

ANY_AUTH_ROUTES = {
    ("GET", f"{API}/me"),
    ("GET", f"{API}/schemas"),
    ("GET", f"{API}/reference/catalogue"),
    ("GET", f"{API}/reference/geographies"),
    ("GET", f"{API}/reference/commodities"),
    ("GET", f"{API}/reference/indicators"),
    ("GET", f"{API}/reference/markets"),
}

READ_GOVERNANCE_ROUTES = {
    ("GET", f"{API}/data-sources"),
    ("GET", f"{API}/datasets"),
    ("GET", f"{API}/datasets/{{dataset_id}}"),
    ("GET", f"{API}/ingestion-jobs"),
    ("GET", f"{API}/ingestion-jobs/{{job_id}}"),
    ("GET", f"{API}/quality-issues"),
}

READ_INTEL_ROUTES = {
    ("GET", f"{API}/dashboard/overview"),
    ("GET", f"{API}/dashboard/freshness"),
    ("GET", f"{API}/dashboard/alerts"),
    ("GET", f"{API}/dashboard/reports"),
    ("GET", f"{API}/farmchain/production"),
    ("GET", f"{API}/farmchain/weather"),
    ("GET", f"{API}/farmchain/storage"),
    ("GET", f"{API}/farmchain/food-security"),
    ("GET", f"{API}/farmchain/surplus-deficit"),
    ("GET", f"{API}/farmchain/recommendations"),
    ("GET", f"{API}/farmchain/forecasts"),
    ("GET", f"{API}/farmchain/summary"),
    ("GET", f"{API}/marketpulse/prices"),
    ("GET", f"{API}/marketpulse/comparison"),
    ("GET", f"{API}/marketpulse/availability"),
    ("GET", f"{API}/marketpulse/demand"),
    ("GET", f"{API}/marketpulse/opportunities"),
    ("GET", f"{API}/marketpulse/forecasts"),
    ("GET", f"{API}/marketpulse/summary"),
    ("GET", f"{API}/ere/relationships"),
    ("GET", f"{API}/ere/relationships/{{relationship_id}}"),
    ("GET", f"{API}/ere/impacts"),
    ("GET", f"{API}/ere/evaluations"),
    ("GET", f"{API}/forecast/models"),
    ("GET", f"{API}/forecast-jobs/{{job_id}}"),
    ("GET", f"{API}/forecasts"),
    ("GET", f"{API}/forecasts/{{run_id}}"),
    ("GET", f"{API}/forecasts/{{run_id}}/evaluation"),
    ("GET", f"{API}/freshness"),
    ("GET", f"{API}/observations/{{observation_id}}"),
    ("GET", f"{API}/lineage"),
}

AUDIT_ROUTES = {("GET", f"{API}/audit-events")}
WRITE_GOVERNANCE_ROUTES = {
    ("POST", f"{API}/data-sources"),
    ("POST", f"{API}/datasets"),
}
SUBMIT_ROUTES = {("POST", f"{API}/ingestion-jobs")}
ADMIN_ROUTES = {
    ("POST", f"{API}/demo/load"),
    ("POST", f"{API}/demo/reset"),
}
MODEL_WRITE_ROUTES = {("POST", f"{API}/forecast-jobs")}

PROTECTED_ROUTES = (
    ANY_AUTH_ROUTES
    | READ_GOVERNANCE_ROUTES
    | READ_INTEL_ROUTES
    | AUDIT_ROUTES
    | WRITE_GOVERNANCE_ROUTES
    | SUBMIT_ROUTES
    | ADMIN_ROUTES
    | MODEL_WRITE_ROUTES
)


def _dummy_path(path: str) -> str:
    for placeholder in (
        "{dataset_id}",
        "{job_id}",
        "{observation_id}",
        "{relationship_id}",
        "{run_id}",
    ):
        path = path.replace(placeholder, "audit-missing")
    return path


def _sample_ids(store) -> dict[str, str]:
    dataset = store.get("datasets", "DSET-RAINFALL")
    assert dataset is not None
    job = store.find_one("ingestion_jobs")
    assert job is not None
    run = store.find_one("forecast_runs")
    assert run is not None
    observation = next(
        obs for obs in store.all("observations") if obs["dataset_id"] == dataset["id"]
    )
    return {
        "dataset_id": dataset["id"],
        "job_id": job["id"],
        "run_id": run["id"],
        "observation_id": observation["id"],
    }


def _resolved_path(path: str, ids: dict[str, str]) -> str:
    if path.startswith(f"{API}/ingestion-jobs/"):
        path = path.replace("{job_id}", ids["job_id"])
    if path.startswith(f"{API}/forecast-jobs/"):
        path = path.replace("{job_id}", ids["run_id"])
    return (
        path.replace("{dataset_id}", ids["dataset_id"])
        .replace("{observation_id}", ids["observation_id"])
        .replace("{relationship_id}", "REL-FC-01")
        .replace("{run_id}", ids["run_id"])
    )


def _request_kwargs(method: str, path: str) -> dict:
    if method == "POST" and path.endswith("/data-sources"):
        return {"json": {"name": "Audit source", "organization_code": "ORG-MOA"}}
    if method == "POST" and path.endswith("/datasets"):
        return {
            "json": {
                "name": "Audit dataset",
                "source_id": "SRC-MOA",
                "schema_type": "rainfall",
            }
        }
    if method == "POST" and path.endswith("/forecast-jobs"):
        return {"json": {"target_code": "PRODUCTION_TONNES", "commodity_id": "MAIZE"}}
    if method == "POST" and path.endswith("/ingestion-jobs"):
        return {
            "data": {"dataset_id": "DSET-PRODUCTION"},
            "files": {
                "file": (
                    "audit.csv",
                    b"district,month,crop,production_tonnes\nLusaka,2031-01,Maize,10\n",
                    "text/csv",
                )
            },
        }
    return {}


def _assert(client, method: str, path: str, expected: int, headers=None, **kwargs):
    response = client.request(method, path, headers=headers, **kwargs)
    assert response.status_code == expected, (
        f"{method} {path}: expected {expected}, got {response.status_code}: "
        f"{response.text[:500]}"
    )
    return response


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


def _make_user(store, org: str, role: str) -> tuple[str, str]:
    suffix = uuid.uuid4().hex[:8]
    email = f"{org.lower()}-{suffix}@audit.test"
    store.insert(
        "users",
        {
            "id": f"USR-AUDIT-{suffix.upper()}",
            "email": email,
            "display_name": f"Audit {role} {org}",
            "role": role,
            "organization_code": org,
            "status": "active",
            "password_hash": hash_password("AuditPass123!"),
            "created_at": "2026-12-04T00:00:00Z",
        },
    )
    return email, "AuditPass123!"


def _make_source(store, org: str) -> dict:
    suffix = uuid.uuid4().hex[:8]
    return service.register_source(
        store,
        "test:audit",
        {
            "id": f"SRC-AUDIT-{suffix.upper()}",
            "name": f"Audit source {org}",
            "provider": "audit",
            "organization_code": org,
            "source_type": "institutional",
            "classification": "internal",
            "is_synthetic": False,
        },
    )


def _make_dataset(store, source: dict, name: str) -> dict:
    suffix = uuid.uuid4().hex[:8]
    return service.register_dataset(
        store,
        "test:audit",
        {
            "id": f"DSET-AUDIT-{suffix.upper()}",
            "name": name,
            "description": "audit dataset",
            "source_id": source["id"],
            "schema_type": "production",
            "domain": "farmchain",
            "classification": "internal",
        },
    )


def _make_production_observation(
    store, dataset: dict, month: str, value: float
) -> dict:
    observation = {
        "id": f"obs_{uuid.uuid4().hex[:12]}",
        "indicator_code": "PRODUCTION_TONNES",
        "indicator_name": "Crop production",
        "domain": "farmchain",
        "geography_id": "ZM-LUSAKA-LUSAKA",
        "geography_name": "Lusaka",
        "province_code": "ZM-LUSAKA",
        "commodity_id": "MAIZE",
        "commodity_name": "Maize",
        "market_id": None,
        "observation_period": month,
        "observed_from": f"{month}-01",
        "observed_to": f"{month}-28",
        "value": value,
        "unit_code": "TONNE",
        "status_type": "actual",
        "quality_status": "accepted",
        "source_id": dataset["source_id"],
        "dataset_id": dataset["id"],
        "dataset_version_id": "dver_audit",
        "ingestion_job_id": "job_audit",
        "access_classification": "internal",
        "attributes": {},
        "lineage": {"source_row": {}, "transformations": []},
        "created_at": "2026-12-04T00:00:00Z",
        "ingested_at": "2026-12-04T00:00:00Z",
    }
    store.insert("observations", observation)
    return observation


def test_route_inventory_covers_every_openapi_endpoint():
    from app.main import app

    actual = {
        (method.upper(), path)
        for path, operations in app.openapi().get("paths", {}).items()
        for method in operations
        if method.lower() in {"get", "post", "put", "patch", "delete"}
    }
    assert actual == PUBLIC_ROUTES | PROTECTED_ROUTES
    assert len(PROTECTED_ROUTES) == 51


@pytest.mark.parametrize("method,path", sorted(PROTECTED_ROUTES))
def test_unauthenticated_endpoint_rejected(client, method: str, path: str):
    _assert(
        client,
        method,
        _dummy_path(path),
        401,
        **_request_kwargs(method, path),
    )


def test_public_endpoints_are_explicitly_public(client):
    assert client.get("/health").status_code == 200
    assert client.get("/").status_code == 200
    assert client.get(f"{API}/auth/demo-accounts").status_code == 200
    assert (
        client.post(
            f"{API}/auth/login",
            json={"email": "analyst@zein.gov.zm", "password": "Analyst123!"},
        ).status_code
        == 200
    )


def test_any_authenticated_user_can_read_reference_data(client):
    ids = _sample_ids(get_store())
    analyst = login(client, "analyst@zein.gov.zm", "Analyst123!")
    for method, path in sorted(ANY_AUTH_ROUTES):
        _assert(client, method, _resolved_path(path, ids), 200, headers=analyst)


def test_read_governance_endpoints_are_role_and_scope_checked(client):
    store = get_store()
    ids = _sample_ids(store)
    auditor = login(client, "auditor@zein.gov.zm", "Auditor123!")
    contributor = login(client, "contributor@agriculture.gov.zm", "Contributor123!")
    for method, path in sorted(READ_GOVERNANCE_ROUTES):
        resolved = _resolved_path(path, ids)
        _assert(client, method, resolved, 200, headers=auditor)
        _assert(client, method, resolved, 403, headers=contributor)


def test_read_intel_endpoints_are_role_checked(client):
    store = get_store()
    ids = _sample_ids(store)
    analyst = login(client, "analyst@zein.gov.zm", "Analyst123!")
    steward = login(client, "steward@agriculture.gov.zm", "Steward123!")
    for method, path in sorted(READ_INTEL_ROUTES):
        resolved = _resolved_path(path, ids)
        _assert(client, method, resolved, 200, headers=analyst)
        _assert(client, method, resolved, 403, headers=steward)


def test_audit_read_is_admin_or_auditor_only(client):
    auditor = login(client, "auditor@zein.gov.zm", "Auditor123!")
    admin = login(client, "admin@zein.gov.zm", "Admin123!")
    analyst = login(client, "analyst@zein.gov.zm", "Analyst123!")
    _assert(client, "GET", f"{API}/audit-events", 200, headers=auditor)
    _assert(client, "GET", f"{API}/audit-events", 200, headers=admin)
    _assert(client, "GET", f"{API}/audit-events", 403, headers=analyst)


def test_write_endpoints_enforce_roles_and_audit_role_denials(client):
    store = get_store()
    steward = login(client, "steward@agriculture.gov.zm", "Steward123!")
    contributor = login(client, "contributor@agriculture.gov.zm", "Contributor123!")
    analyst = login(client, "analyst@zein.gov.zm", "Analyst123!")
    auditor = login(client, "auditor@zein.gov.zm", "Auditor123!")

    suffix = uuid.uuid4().hex[:8]
    source = client.post(
        f"{API}/data-sources",
        headers=steward,
        json={"name": f"Audit source {suffix}", "provider": "audit"},
    )
    assert source.status_code == 201, source.text
    assert source.json()["organization_code"] == "ORG-MOA"

    dataset = client.post(
        f"{API}/datasets",
        headers=steward,
        json={
            "name": f"Audit dataset {suffix}",
            "source_id": "SRC-MOA",
            "schema_type": "rainfall",
        },
    )
    assert dataset.status_code == 201, dataset.text
    assert dataset.json()["owner_organization"] == "ORG-MOA"

    for path, kwargs in (
        (
            f"{API}/data-sources",
            {"json": {"name": "Denied source", "organization_code": "ORG-MOA"}},
        ),
        (
            f"{API}/datasets",
            {
                "json": {
                    "name": "Denied dataset",
                    "source_id": "SRC-MOA",
                    "schema_type": "rainfall",
                }
            },
        ),
    ):
        _assert(client, "POST", path, 403, headers=contributor, **kwargs)

    upload = _request_kwargs("POST", f"{API}/ingestion-jobs")
    response = client.post(f"{API}/ingestion-jobs", headers=contributor, **upload)
    assert response.status_code == 201, response.text
    _assert(
        client,
        "POST",
        f"{API}/ingestion-jobs",
        403,
        headers=auditor,
        **upload,
    )

    _assert(
        client,
        "POST",
        f"{API}/data-sources",
        403,
        headers=analyst,
        json={"name": "Denied source", "organization_code": "ORG-MOA"},
    )

    role_denials = store.find("audit_events", action="access.role.denied")
    assert any(
        event.get("actor") == "contributor@agriculture.gov.zm" for event in role_denials
    )
    assert any(event.get("actor") == "auditor@zein.gov.zm" for event in role_denials)


def test_model_write_and_admin_endpoints_enforce_roles(client):
    store = get_store()
    model = login(client, "modeler@zein.gov.zm", "Model123!")
    analyst = login(client, "analyst@zein.gov.zm", "Analyst123!")
    admin = login(client, "admin@zein.gov.zm", "Admin123!")

    forecast = client.post(
        f"{API}/forecast-jobs",
        headers=model,
        json={"target_code": "PRODUCTION_TONNES", "commodity_id": "MAIZE"},
    )
    assert forecast.status_code == 201, forecast.text
    assert forecast.json()["status"] in {"completed", "insufficient_data"}

    _assert(
        client,
        "POST",
        f"{API}/forecast-jobs",
        403,
        headers=analyst,
        json={"target_code": "PRODUCTION_TONNES", "commodity_id": "MAIZE"},
    )
    _assert(client, "POST", f"{API}/demo/load?force=false", 201, headers=admin)
    _assert(client, "POST", f"{API}/demo/load?force=false", 403, headers=analyst)

    before = store.count("audit_events", action="demo.reset")
    reset = client.post(f"{API}/demo/reset", headers=admin)
    assert reset.status_code == 200, reset.text
    assert store.count("audit_events", action="demo.reset") > before
    _assert(client, "POST", f"{API}/demo/reset", 403, headers=analyst)


def test_suspended_user_is_rejected_after_token_issue(client):
    store = get_store()
    suffix = uuid.uuid4().hex[:6].upper()
    org = f"ORG-SUSPEND-{suffix}"
    _make_org(store, org, f"Suspended org {suffix}")
    email, password = _make_user(store, org, "analyst")
    headers = login(client, email, password)
    _assert(client, "GET", f"{API}/me", 200, headers=headers)
    user = store.find_one("users", email=email)
    assert user is not None
    store.update("users", user["id"], {"status": "suspended"})
    _assert(client, "GET", f"{API}/me", 401, headers=headers)
    suspended_login = client.post(
        f"{API}/auth/login", json={"email": email, "password": password}
    )
    assert suspended_login.status_code == 403


def test_cross_organisation_lineage_and_derived_outputs_are_denied(client):
    store = get_store()
    suffix = uuid.uuid4().hex[:6].upper()
    org_a = f"ORG-AUDIT-A-{suffix}"
    org_b = f"ORG-AUDIT-B-{suffix}"
    _make_org(store, org_a, f"Audit org A {suffix}")
    _make_org(store, org_b, f"Audit org B {suffix}")

    analyst_a_email, analyst_a_password = _make_user(store, org_a, "analyst")
    analyst_b_email, analyst_b_password = _make_user(store, org_b, "analyst")
    model_a_email, model_a_password = _make_user(store, org_a, "model_analyst")
    source_a = _make_source(store, org_a)
    dataset_a = _make_dataset(store, source_a, "Audit restricted dataset A")
    observation_a = None
    for month in range(1, 13):
        observation_a = _make_production_observation(
            store, dataset_a, f"2024-{month:02d}", 100 + month
        )

    analyst_a = login(client, analyst_a_email, analyst_a_password)
    analyst_b = login(client, analyst_b_email, analyst_b_password)
    model_a = login(client, model_a_email, model_a_password)
    admin = login(client, "admin@zein.gov.zm", "Admin123!")

    assert observation_a is not None
    _assert(
        client,
        "GET",
        f"{API}/observations/{observation_a['id']}",
        403,
        headers=analyst_b,
    )
    _assert(
        client,
        "GET",
        f"{API}/lineage?dataset_id={dataset_a['id']}",
        403,
        headers=analyst_b,
    )
    denials = store.find("audit_events", action="dataset.read.denied")
    assert any(
        event.get("actor") == analyst_b_email
        and event.get("resource_id") == dataset_a["id"]
        for event in denials
    )

    impact_id = f"CHAIN-AUDIT-{suffix}"
    store.insert(
        "impact_evaluations",
        {
            "id": impact_id,
            "commodity_id": "MAIZE",
            "dataset_ids": [dataset_a["id"]],
            "demo_scope": False,
        },
    )
    forecast = client.post(
        f"{API}/forecast-jobs",
        headers=model_a,
        json={
            "target_code": "PRODUCTION_TONNES",
            "commodity_id": "MAIZE",
            "horizon_months": 3,
        },
    )
    assert forecast.status_code == 201, forecast.text
    run_id = forecast.json()["forecast_run_id"]

    for headers in (analyst_b, admin):
        evaluations = client.get(f"{API}/ere/evaluations", headers=headers)
        assert evaluations.status_code == 200, evaluations.text
        assert impact_id not in {
            item["id"] for item in evaluations.json()["evaluations"]
        }
        for path in (
            f"{API}/forecast-jobs/{run_id}",
            f"{API}/forecasts/{run_id}",
            f"{API}/forecasts/{run_id}/evaluation",
        ):
            _assert(client, "GET", path, 404, headers=headers)
        forecasts = client.get(f"{API}/forecasts", headers=headers)
        assert forecasts.status_code == 200, forecasts.text
        assert run_id not in {run["id"] for run in forecasts.json()["runs"]}
        dashboard = client.get(f"{API}/dashboard/overview", headers=headers)
        assert dashboard.status_code == 200, dashboard.text
        cards = dashboard.json().get("forecasts", [])
        assert run_id not in {card.get("forecast_run_id") for card in cards}

    own_forecast = client.get(f"{API}/forecasts/{run_id}", headers=model_a)
    assert own_forecast.status_code == 200, own_forecast.text
    own_evaluations = client.get(f"{API}/ere/evaluations", headers=analyst_a)
    assert own_evaluations.status_code == 200, own_evaluations.text
    assert impact_id in {
        item["id"] for item in own_evaluations.json()["evaluations"]
    }


def _make_supply_demand_observations(store, dataset: dict, *, deficit: bool) -> None:
    # Two districts in the same dataset: one surplus, one deficit. Same geography
    # pair/commodity is reused across organisations to exercise ID isolation.
    geos = [
        ("ZM-LUSAKA-LUSAKA", "Lusaka"),
        ("ZM-LUSAKA-CHONGWE", "Chongwe"),
    ]
    for month in range(1, 13):
        period = f"2025-{month:02d}"
        for geo_id, geo_name in geos:
            is_deficit_geo = geo_id == "ZM-LUSAKA-LUSAKA"
            production = 50.0 if is_deficit_geo else 300.0
            demand = 200.0 if is_deficit_geo else 100.0
            # flip magnitudes for the second org only by caller choice? No - caller
            # passes deficit flag to make the same target district deficit in both.
            if not deficit:
                production, demand = demand, production
            for indicator_code, value, unit in (
                ("PRODUCTION_TONNES", production, "TONNE"),
                ("DEMAND_TONNES", demand, "TONNE"),
            ):
                store.insert(
                    "observations",
                    {
                        "id": f"obs_{uuid.uuid4().hex[:12]}",
                        "indicator_code": indicator_code,
                        "indicator_name": indicator_code,
                        "domain": "farmchain",
                        "geography_id": geo_id,
                        "geography_name": geo_name,
                        "province_code": "ZM-LUSAKA",
                        "commodity_id": "MAIZE",
                        "commodity_name": "Maize",
                        "market_id": None,
                        "observation_period": period,
                        "observed_from": f"{period}-01",
                        "observed_to": f"{period}-28",
                        "value": value,
                        "unit_code": unit,
                        "status_type": "actual",
                        "quality_status": "accepted",
                        "source_id": dataset["source_id"],
                        "dataset_id": dataset["id"],
                        "dataset_version_id": "dver_audit_scope",
                        "ingestion_job_id": "job_audit_scope",
                        "access_classification": "internal",
                        "attributes": {},
                        "lineage": {"source_row": {}, "transformations": []},
                        "created_at": "2026-12-04T00:00:00Z",
                        "ingested_at": "2026-12-04T00:00:00Z",
                    },
                )


def test_same_commodity_geography_outputs_are_isolated_per_org(client):
    store = get_store()
    suffix = uuid.uuid4().hex[:6].upper()
    org_a = f"ORG-SCOPE-A-{suffix}"
    org_b = f"ORG-SCOPE-B-{suffix}"
    _make_org(store, org_a, f"Scope org A {suffix}")
    _make_org(store, org_b, f"Scope org B {suffix}")

    analyst_a_email, analyst_a_password = _make_user(store, org_a, "analyst")
    analyst_b_email, analyst_b_password = _make_user(store, org_b, "analyst")
    source_a = _make_source(store, org_a)
    source_b = _make_source(store, org_b)
    dataset_a = _make_dataset(store, source_a, "Scope dataset A")
    dataset_b = _make_dataset(store, source_b, "Scope dataset B")
    _make_supply_demand_observations(store, dataset_a, deficit=True)
    _make_supply_demand_observations(store, dataset_b, deficit=True)

    analyst_a = login(client, analyst_a_email, analyst_a_password)
    analyst_b = login(client, analyst_b_email, analyst_b_password)
    admin = login(client, "admin@zein.gov.zm", "Admin123!")

    rec_a = client.get(
        f"{API}/farmchain/recommendations?commodity_id=MAIZE", headers=analyst_a
    )
    rec_b = client.get(
        f"{API}/farmchain/recommendations?commodity_id=MAIZE", headers=analyst_b
    )
    assert rec_a.status_code == 200, rec_a.text
    assert rec_b.status_code == 200, rec_b.text
    ids_a = {item["id"] for item in rec_a.json()["options"]}
    ids_b = {item["id"] for item in rec_b.json()["options"]}
    assert ids_a, "org A should generate a recommendation"
    assert ids_b, "org B should generate a recommendation"
    assert ids_a.isdisjoint(ids_b), "derived IDs must not collide across org scopes"

    impact_a = client.get(f"{API}/ere/impacts?commodity_id=MAIZE", headers=analyst_a)
    impact_b = client.get(f"{API}/ere/impacts?commodity_id=MAIZE", headers=analyst_b)
    assert impact_a.status_code == 200, impact_a.text
    assert impact_b.status_code == 200, impact_b.text
    impact_id_a = impact_a.json()["chain_id"]
    impact_id_b = impact_b.json()["chain_id"]
    assert impact_id_a != impact_id_b

    # Each org sees only its own derived records.
    eval_a = client.get(f"{API}/ere/evaluations", headers=analyst_a).json()["evaluations"]
    eval_b = client.get(f"{API}/ere/evaluations", headers=analyst_b).json()["evaluations"]
    eval_a_ids = {item["id"] for item in eval_a}
    eval_b_ids = {item["id"] for item in eval_b}
    assert impact_id_a in eval_a_ids
    assert impact_id_b not in eval_a_ids
    assert impact_id_b in eval_b_ids
    assert impact_id_a not in eval_b_ids

    recs_after_a = client.get(
        f"{API}/farmchain/recommendations?commodity_id=MAIZE", headers=analyst_a
    ).json()["options"]
    recs_after_b = client.get(
        f"{API}/farmchain/recommendations?commodity_id=MAIZE", headers=analyst_b
    ).json()["options"]
    assert {item["id"] for item in recs_after_a} == ids_a
    assert {item["id"] for item in recs_after_b} == ids_b
    assert all(item["dataset_ids"] == [dataset_a["id"]] for item in recs_after_a)
    assert all(item["dataset_ids"] == [dataset_b["id"]] for item in recs_after_b)

    admin_evals = client.get(f"{API}/ere/evaluations", headers=admin).json()[
        "evaluations"
    ]
    admin_ids = {item["id"] for item in admin_evals}
    assert impact_id_a not in admin_ids
    assert impact_id_b not in admin_ids
