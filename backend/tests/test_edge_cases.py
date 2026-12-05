"""Priority-4: invalid-data edge cases through the real ingestion pipeline."""

from __future__ import annotations

from app.store import get_store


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


def test_missing_rainfall_is_rejected_not_zero(client, admin_headers):
    response = _upload(
        client,
        admin_headers,
        "DSET-RAINFALL",
        b"district,month,rainfall_mm\nLusaka,2030-01,\n",
    )
    assert response.status_code == 201, response.text
    job = response.json()
    assert job["rows_rejected"] == 1
    assert job["observations_accepted"] == 0

    codes = {issue["code"] for issue in _issues(client, admin_headers, job["id"])}
    assert "MISSING_VALUE" in codes

    store = get_store()
    zero_rows = [
        obs
        for obs in store.all("observations")
        if obs.get("dataset_id") == "DSET-RAINFALL"
        and obs.get("observation_period") == "2030-01"
        and obs.get("indicator_code") == "RAINFALL_MM"
    ]
    assert zero_rows == [], "missing rainfall must not be coerced to zero"


def test_unknown_commodity_is_rejected(client, admin_headers):
    response = _upload(
        client,
        admin_headers,
        "DSET-PRODUCTION",
        b"district,month,crop,production_tonnes\nLusaka,2030-02,Unobtainium,10\n",
    )
    job = response.json()
    assert job["rows_rejected"] == 1
    codes = {issue["code"] for issue in _issues(client, admin_headers, job["id"])}
    assert "UNKNOWN_COMMODITY" in codes


def test_missing_or_unknown_geography_is_rejected(client, admin_headers):
    response = _upload(
        client,
        admin_headers,
        "DSET-RAINFALL",
        b"district,month,rainfall_mm\n,2030-03,20\nAtlantis,2030-03,20\n",
    )
    job = response.json()
    assert job["rows_rejected"] == 2
    assert job["observations_accepted"] == 0
    codes = {issue["code"] for issue in _issues(client, admin_headers, job["id"])}
    assert "UNKNOWN_GEOGRAPHY" in codes


def test_invalid_date_is_rejected(client, admin_headers):
    response = _upload(
        client,
        admin_headers,
        "DSET-MARKET-PRICES",
        b"market,commodity,date,price_zmw,unit,currency\n"
        b"Lusaka City Market,Maize,2030-13-40,10,kg,ZMW\n",
    )
    job = response.json()
    assert job["rows_rejected"] == 1
    codes = {issue["code"] for issue in _issues(client, admin_headers, job["id"])}
    assert "INVALID_DATE" in codes


def test_wrong_unit_is_rejected_without_conversion(client, admin_headers):
    response = _upload(
        client,
        admin_headers,
        "DSET-MARKET-PRICES",
        b"market,commodity,date,price_zmw,unit,currency\n"
        b"Lusaka City Market,Maize,2030-01-15,10,lb,ZMW\n",
    )
    job = response.json()
    assert job["rows_rejected"] == 1
    codes = {issue["code"] for issue in _issues(client, admin_headers, job["id"])}
    assert "UNSUPPORTED_UNIT" in codes


def test_empty_file_is_rejected_with_clear_message(client, admin_headers):
    response = _upload(client, admin_headers, "DSET-RAINFALL", b"")
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "EMPTY_FILE"


def test_missing_required_column_fails_schema_validation(client, admin_headers):
    response = _upload(
        client,
        admin_headers,
        "DSET-RAINFALL",
        b"district,month\nLusaka,2030-04\n",
    )
    job = response.json()
    assert job["status"] == "failed"
    assert job["rows_accepted"] == 0
    codes = {issue["code"] for issue in _issues(client, admin_headers, job["id"])}
    assert "MISSING_COLUMNS" in codes


def test_duplicate_reupload_is_detected(client, admin_headers):
    csv = b"district,month,rainfall_mm\nLusaka,2030-06,44.5\n"
    first = _upload(client, admin_headers, "DSET-RAINFALL", csv).json()
    assert first["observations_accepted"] == 1

    second = _upload(client, admin_headers, "DSET-RAINFALL", csv).json()
    assert second["observations_accepted"] == 0
    assert second["rows_duplicate"] == 1
    assert second["status"] != "failed"


def test_partially_invalid_file_accepts_valid_rows(client, admin_headers):
    response = _upload(
        client,
        admin_headers,
        "DSET-RAINFALL",
        b"district,month,rainfall_mm\nLusaka,2030-07,30\nAtlantis,2030-07,30\n",
    )
    job = response.json()
    assert job["rows_accepted"] == 1
    assert job["rows_rejected"] == 1
    assert job["status"] == "completed_with_issues"
