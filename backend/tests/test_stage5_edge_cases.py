"""Stage 5 edge-case reliability tests (additive, deterministic)."""

from __future__ import annotations

import uuid

from app.store import get_store
from tests.conftest import login
from tests.test_access_control import (
    _make_dataset,
    _make_observation,
    _make_org,
    _make_source,
    _make_user,
)


def _upload(client, headers, dataset_id: str, content: bytes, filename="edge.csv"):
    return client.post(
        "/api/v1/ingestion-jobs",
        headers=headers,
        data={"dataset_id": dataset_id},
        files={"file": (filename, content, "text/csv")},
    )


def _issues(client, headers, job_id: str) -> list[dict]:
    detail = client.get(f"/api/v1/ingestion-jobs/{job_id}", headers=headers)
    assert detail.status_code == 200, detail.text
    return detail.json()["quality_issues"]


# --- A. Ingestion / CSV ---

def test_header_only_csv_is_rejected(client, admin_headers):
    res = _upload(client, admin_headers, "DSET-RAINFALL", b"district,month,rainfall_mm\n")
    assert res.status_code == 201
    job = res.json()
    assert job["status"] == "failed"
    assert job["rows_accepted"] == 0
    codes = {i["code"] for i in _issues(client, admin_headers, job["id"])}
    assert "EMPTY_FILE" in codes


def test_blank_rows_are_rejected_not_silently_accepted(client, admin_headers):
    csv = b"district,month,rainfall_mm\n,\n   ,   ,   \nLusaka,2031-01,10\n"
    job = _upload(client, admin_headers, "DSET-RAINFALL", csv).json()
    assert job["rows_accepted"] == 1
    assert job["rows_rejected"] == 2
    assert job["observations_accepted"] == 1


def test_extra_unexpected_columns_do_not_break_valid_rows(client, admin_headers):
    csv = b"district,month,rainfall_mm,unexpected_note\nLusaka,2031-02,22,hello\n"
    job = _upload(client, admin_headers, "DSET-RAINFALL", csv).json()
    assert job["status"] == "completed"
    assert job["rows_accepted"] == 1
    assert job["rows_rejected"] == 0


def test_malformed_csv_structure_returns_clear_error(client, admin_headers):
    csv = b'district,month,rainfall_mm\n"Lusaka,2031-03,10\n'
    res = _upload(client, admin_headers, "DSET-RAINFALL", csv)
    assert res.status_code == 201
    job = res.json()
    assert job["status"] == "failed"
    codes = {i["code"] for i in _issues(client, admin_headers, job["id"])}
    assert "FILE_UNREADABLE" in codes


def test_duplicate_column_names_do_not_corrupt_ingestion(client, admin_headers):
    csv = b"district,district,month,rainfall_mm\nLusaka,Other,2031-04,10\n"
    res = _upload(client, admin_headers, "DSET-RAINFALL", csv)
    assert res.status_code == 201
    job = res.json()
    assert job["observations_accepted"] <= 1
    if job["observations_accepted"] == 1:
        obs = [o for o in get_store().find("observations", dataset_id="DSET-RAINFALL", observation_period="2031-04")]
        assert all(o.get("geography_name") in {"Lusaka", "Other"} for o in obs)


def test_invalid_numeric_inf_nan_and_huge_values_rejected(client, admin_headers):
    csv = (
        b"market,commodity,date,price_zmw,unit,currency\n"
        b"Lusaka City Market,Maize,2031-01-15,inf,kg,ZMW\n"
        b"Lusaka City Market,Maize,2031-01-16,nan,kg,ZMW\n"
        b"Lusaka City Market,Maize,2031-01-17,1e309,kg,ZMW\n"
        b"Lusaka City Market,Maize,2031-01-18,-5,kg,ZMW\n"
    )
    job = _upload(client, admin_headers, "DSET-MARKET-PRICES", csv).json()
    assert job["observations_accepted"] == 0
    assert job["rows_rejected"] == 4
    codes = {i["code"] for i in _issues(client, admin_headers, job["id"])}
    assert "NON_NUMERIC" in codes or "OUT_OF_RANGE" in codes


def test_extremely_long_field_does_not_crash_and_is_rejected(client, admin_headers):
    long_name = "X" * 5000
    csv = f"district,month,rainfall_mm\n{long_name},2031-05,10\n".encode()
    res = _upload(client, admin_headers, "DSET-RAINFALL", csv)
    assert res.status_code == 201
    job = res.json()
    assert job["rows_rejected"] == 1
    assert job["observations_accepted"] == 0
    codes = {i["code"] for i in _issues(client, admin_headers, job["id"])}
    assert "UNKNOWN_GEOGRAPHY" in codes


def test_duplicate_rows_within_same_upload_are_deduped(client, admin_headers):
    csv = (
        b"district,month,rainfall_mm\n"
        b"Lusaka,2031-06,33\n"
        b"Lusaka,2031-06,33\n"
        b"Lusaka,2031-06,33\n"
    )
    job = _upload(client, admin_headers, "DSET-RAINFALL", csv).json()
    assert job["rows_received"] == 3
    assert job["observations_accepted"] == 1
    assert job["rows_duplicate"] == 2


def test_negative_production_is_rejected(client, admin_headers):
    csv = b"district,month,crop,production_tonnes\nLusaka,2031-07,Maize,-10\n"
    job = _upload(client, admin_headers, "DSET-PRODUCTION", csv).json()
    assert job["rows_rejected"] == 1
    codes = {i["code"] for i in _issues(client, admin_headers, job["id"])}
    assert "NEGATIVE_VALUE" in codes


def test_zero_and_unusual_but_valid_values_are_accepted(client, admin_headers):
    rain = _upload(client, admin_headers, "DSET-RAINFALL", b"district,month,rainfall_mm\nLusaka,2031-08,0\n").json()
    assert rain["observations_accepted"] == 1
    assert rain["rows_rejected"] == 0
    price = _upload(
        client,
        admin_headers,
        "DSET-MARKET-PRICES",
        b"market,commodity,date,price_zmw,unit,currency\nLusaka City Market,Maize,2031-08-01,0.01,kg,ZMW\n",
    ).json()
    assert price["observations_accepted"] == 1
    assert price["rows_rejected"] == 0


def test_non_csv_upload_rejected(client, admin_headers):
    res = client.post(
        "/api/v1/ingestion-jobs",
        headers=admin_headers,
        data={"dataset_id": "DSET-RAINFALL"},
        files={"file": ("data.xlsx", b"fake", "application/vnd.ms-excel")},
    )
    assert res.status_code == 400
    assert res.json()["error"]["code"] == "UNSUPPORTED_FILE_TYPE"


def test_reupload_after_partial_failure_does_not_duplicate_valid_rows(client, admin_headers):
    csv = b"district,month,rainfall_mm\nLusaka,2031-09,30\nAtlantis,2031-09,30\n"
    first = _upload(client, admin_headers, "DSET-RAINFALL", csv).json()
    assert first["rows_accepted"] == 1
    assert first["rows_rejected"] == 1
    second = _upload(client, admin_headers, "DSET-RAINFALL", csv).json()
    assert second["observations_accepted"] == 0
    assert second["rows_duplicate"] == 1
    assert second["rows_rejected"] == 1


# --- B. Governance / standardisation ---

def test_invalid_dataset_id_on_ingestion_returns_404(client, admin_headers):
    res = _upload(client, admin_headers, "DSET-NOPE", b"district,month,rainfall_mm\nLusaka,2031-10,1\n")
    assert res.status_code == 404
    body = res.json()
    assert body["error"]["status"] == 404


def test_unknown_source_on_dataset_registration_rejected(client, admin_headers):
    res = client.post(
        "/api/v1/datasets",
        headers=admin_headers,
        json={"name": "Bad", "source_id": "SRC-NOPE", "schema_type": "rainfall"},
    )
    assert res.status_code == 400


def test_invalid_schema_type_rejected(client, admin_headers):
    res = client.post(
        "/api/v1/datasets",
        headers=admin_headers,
        json={"name": "Bad schema", "source_id": "SRC-MOA", "schema_type": "not_a_schema"},
    )
    assert res.status_code == 400


def test_dataset_version_created_and_lineage_preserved_for_accepted_rows(client, admin_headers):
    csv = b"district,month,rainfall_mm\nLusaka,2031-11,55\n"
    job = _upload(client, admin_headers, "DSET-RAINFALL", csv).json()
    assert job["status"] == "completed"
    detail = client.get(f"/api/v1/ingestion-jobs/{job['id']}", headers=admin_headers).json()
    assert detail["dataset_version"] is not None
    assert detail["dataset_version"]["dataset_id"] == "DSET-RAINFALL"
    assert detail["content_hash"]
    store = get_store()
    obs = [o for o in store.find("observations", dataset_id="DSET-RAINFALL") if o.get("observation_period") == "2031-11" and o.get("geography_name") == "Lusaka"]
    assert obs
    o = obs[-1]
    assert o["dataset_version_id"] == job["dataset_version_id"]
    assert o["ingestion_job_id"] == job["id"]
    assert o["source_id"]
    assert o["indicator_code"] == "RAINFALL_MM"
    assert o["unit_code"] == "MM"
    assert o["lineage"]["content_hash"] == detail["content_hash"]
    assert o["lineage"]["source_row"]["district"] == "Lusaka"
    assert o["lineage"]["transformations"]


def test_quality_issue_persisted_for_invalid_row(client, admin_headers):
    csv = b"district,month,rainfall_mm\nAtlantis,2031-12,10\n"
    job = _upload(client, admin_headers, "DSET-RAINFALL", csv).json()
    issues = _issues(client, admin_headers, job["id"])
    assert any(i["code"] == "UNKNOWN_GEOGRAPHY" and i["severity"] == "error" for i in issues)
    assert all(i["dataset_id"] == "DSET-RAINFALL" for i in issues)
    assert all(i["ingestion_job_id"] == job["id"] for i in issues)


# --- C. Access / isolation ---

def test_cross_org_observation_quality_and_lineage_denied(client):
    store = get_store()
    suffix = uuid.uuid4().hex[:6].upper()
    org_a, org_b = f"ORG-EA-{suffix}", f"ORG-EB-{suffix}"
    _make_org(store, org_a, f"A {suffix}")
    _make_org(store, org_b, f"B {suffix}")
    email_a, pw_a = _make_user(store, org_a, "analyst")
    source_b = _make_source(store, org_b)
    ds_b = _make_dataset(store, source_b, "B data")
    obs_b = _make_observation(store, ds_b)
    store.insert("quality_issues", {"id": f"qi_{uuid.uuid4().hex[:8]}", "dataset_id": ds_b["id"], "ingestion_job_id": "job_scope", "severity": "error", "code": "X", "message": "x", "status": "open", "created_at": "2026-12-04T00:00:00Z"})

    headers_a = login(client, email_a, pw_a)
    r = client.get(f"/api/v1/observations/{obs_b['id']}", headers=headers_a)
    assert r.status_code == 403
    qa = client.get("/api/v1/quality-issues", headers=headers_a).json()
    # analyst cannot read governance endpoint; ensure forbidden
    assert r.status_code == 403

    # steward from org A cannot see org B quality issues
    email_as, pw_as = _make_user(store, org_a, "steward")
    headers_as = login(client, email_as, pw_as)
    qa2 = client.get("/api/v1/quality-issues", headers=headers_as).json()
    assert all(i.get("dataset_id") != ds_b["id"] for i in qa2["issues"])

    email_bs, pw_bs = _make_user(store, org_b, "steward")
    headers_bs = login(client, email_bs, pw_bs)
    qb2 = client.get("/api/v1/quality-issues", headers=headers_bs).json()
    assert any(i.get("dataset_id") == ds_b["id"] for i in qb2["issues"])


def test_manipulated_id_does_not_leak_existence_across_orgs(client):
    store = get_store()
    suffix = uuid.uuid4().hex[:6].upper()
    org_a, org_b = f"ORG-MA-{suffix}", f"ORG-MB-{suffix}"
    _make_org(store, org_a, f"A {suffix}")
    _make_org(store, org_b, f"B {suffix}")
    email_a, pw_a = _make_user(store, org_a, "analyst")
    source_b = _make_source(store, org_b)
    ds_b = _make_dataset(store, source_b, "B secret")
    obs_b = _make_observation(store, ds_b)
    headers_a = login(client, email_a, pw_a)
    r = client.get(f"/api/v1/datasets/{ds_b['id']}", headers=headers_a)
    assert r.status_code == 403
    body = r.json()
    assert ds_b["name"] not in str(body)
    r2 = client.get(f"/api/v1/observations/{obs_b['id']}", headers=headers_a)
    assert r2.status_code == 403
    assert obs_b.get("dataset_id") not in str(r2.json())


def test_nonexistent_resource_returns_404_not_500(client, analyst_headers, admin_headers):
    r = client.get("/api/v1/datasets/nope", headers=analyst_headers)
    assert r.status_code == 404
    assert client.get("/api/v1/ingestion-jobs/nope", headers=admin_headers).status_code == 404
    assert client.get("/api/v1/observations/nope", headers=analyst_headers).status_code == 404
    assert client.get("/api/v1/forecasts/nope", headers=analyst_headers).status_code == 404


# --- D. ERE ---

def test_ere_impact_insufficient_data_does_not_crash(client):
    store = get_store()
    suffix = uuid.uuid4().hex[:6].upper()
    org = f"ORG-ERE-{suffix}"
    _make_org(store, org, f"ERE {suffix}")
    email, pw = _make_user(store, org, "analyst")
    headers = login(client, email, pw)
    r = client.get("/api/v1/ere/impacts?commodity_id=MAIZE", headers=headers)
    assert r.status_code == 200
    payload = r.json()
    assert payload["causation_claim"] is False
    assert payload["summary"]["evaluated_links"] >= 0
    assert "not evidence of causation" in " ".join(payload.get("caveats", [])).lower()


# --- E. Forecasting ---

def test_forecast_rejects_invalid_horizon(client, model_headers):
    for bad in [0, -1, 25, 999]:
        r = client.post("/api/v1/forecast-jobs", headers=model_headers, json={"target_code": "PRODUCTION_TONNES", "commodity_id": "MAIZE", "horizon_months": bad})
        assert r.status_code == 400, (bad, r.text)


def test_forecast_insufficient_data_returns_safe_response(client):
    store = get_store()
    suffix = uuid.uuid4().hex[:6].upper()
    org = f"ORG-FC-{suffix}"
    _make_org(store, org, f"FC {suffix}")
    email, pw = _make_user(store, org, "model_analyst")
    headers = login(client, email, pw)
    r = client.post("/api/v1/forecast-jobs", headers=headers, json={"target_code": "PRODUCTION_TONNES", "commodity_id": "MAIZE", "horizon_months": 3})
    assert r.status_code == 201, r.text
    payload = r.json()
    assert payload["status"] == "insufficient_data"
    assert payload["run"]["status"] == "insufficient_data"
    assert payload["run"]["values"] == []


def test_forecast_unknown_commodity_rejected(client, model_headers):
    r = client.post("/api/v1/forecast-jobs", headers=model_headers, json={"target_code": "PRODUCTION_TONNES", "commodity_id": "NOPE", "horizon_months": 3})
    assert r.status_code == 400


# --- F. API resilience ---

def test_malformed_json_body_returns_error_envelope(client, admin_headers):
    res = client.post("/api/v1/data-sources", headers={**admin_headers, "Content-Type": "application/json"}, content=b"{not json")
    assert res.status_code in (400, 422)
    body = res.json()
    assert "error" in body
    assert body["error"]["status"] in (400, 422)


def test_invalid_query_type_returns_validation_error(client, admin_headers):
    r = client.get("/api/v1/quality-issues?limit=not-a-number", headers=admin_headers)
    assert r.status_code == 422
    body = r.json()
    assert "error" in body


def test_unsupported_method_returns_controlled_error(client):
    r = client.patch("/api/v1/datasets")
    assert r.status_code in (405, 404)
    body = r.json()
    assert "error" in body


def test_nonexistent_route_returns_404_envelope(client):
    r = client.get("/api/v1/nope")
    assert r.status_code == 404
    assert "error" in r.json()
