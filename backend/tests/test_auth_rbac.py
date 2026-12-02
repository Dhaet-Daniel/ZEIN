from __future__ import annotations


def test_unauthenticated_requests_are_rejected(client):
    for path in (
        "/api/v1/dashboard/overview",
        "/api/v1/farmchain/production",
        "/api/v1/ere/relationships",
    ):
        assert client.get(path).status_code == 401


def test_login_rejects_bad_password(client):
    response = client.post(
        "/api/v1/auth/login", json={"email": "analyst@zein.gov.zm", "password": "wrong"}
    )
    assert response.status_code == 401


def test_role_scoped_write_endpoints(client, analyst_headers, auditor_headers):
    forecast = client.post(
        "/api/v1/forecast-jobs",
        headers=analyst_headers,
        json={"target_code": "PRODUCTION_TONNES", "commodity_id": "MAIZE"},
    )
    assert forecast.status_code == 403

    dataset = client.post(
        "/api/v1/datasets",
        headers=analyst_headers,
        json={
            "name": "Test",
            "source_id": "SRC-MOA",
            "schema_type": "rainfall",
            "domain": "farmchain",
        },
    )
    assert dataset.status_code == 403

    ingestion = client.post(
        "/api/v1/ingestion-jobs",
        headers=auditor_headers,
        data={"dataset_id": "DSET-RAINFALL"},
        files={
            "file": (
                "x.csv",
                b"district,month,rainfall_mm\nLusaka,2025-01,10\n",
                "text/csv",
            )
        },
    )
    assert ingestion.status_code == 403


def test_audit_access_is_admin_and_auditor_only(
    client, analyst_headers, auditor_headers, admin_headers
):
    assert (
        client.get("/api/v1/audit-events", headers=auditor_headers).status_code == 200
    )
    assert client.get("/api/v1/audit-events", headers=admin_headers).status_code == 200
    assert (
        client.get("/api/v1/audit-events", headers=analyst_headers).status_code == 403
    )


def test_me_returns_role(client, analyst_headers):
    response = client.get("/api/v1/me", headers=analyst_headers)
    assert response.status_code == 200
    payload = response.json()
    assert payload["role"] == "analyst"
    assert payload["role_label"]
