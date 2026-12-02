from __future__ import annotations

from pathlib import Path

from app.config import settings


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_datasets_registered_and_ingested(client, analyst_headers):
    response = client.get("/api/v1/datasets", headers=analyst_headers)
    assert response.status_code == 200
    datasets = response.json()["datasets"]
    assert len(datasets) >= 3
    assert all(dataset["observation_count"] > 0 for dataset in datasets)


def test_ingestion_jobs_and_quality_quarantine(client, analyst_headers):
    response = client.get("/api/v1/ingestion-jobs", headers=analyst_headers)
    assert response.status_code == 200
    jobs = response.json()["jobs"]
    assert len(jobs) >= 3

    rainfall = next(job for job in jobs if job["dataset_id"] == "DSET-RAINFALL")
    detail = client.get(
        f"/api/v1/ingestion-jobs/{rainfall['id']}", headers=analyst_headers
    )
    assert detail.status_code == 200
    payload = detail.json()
    assert payload["rows_rejected"] >= 1
    assert any(
        issue["code"] == "UNKNOWN_GEOGRAPHY" for issue in payload["quality_issues"]
    )
    assert payload["dataset_version"] is not None
    assert payload["content_hash"]


def test_duplicate_reingest_creates_no_new_observations(client, admin_headers):
    sample = Path(settings.demo_datasets_dir) / "rainfall_monthly.csv"
    content = sample.read_bytes()
    response = client.post(
        "/api/v1/ingestion-jobs",
        headers=admin_headers,
        data={"dataset_id": "DSET-RAINFALL"},
        files={"file": ("rainfall_monthly.csv", content, "text/csv")},
    )
    assert response.status_code == 201, response.text
    job = response.json()
    assert job["observations_accepted"] == 0
    assert job["rows_duplicate"] >= 100
    assert job["status"] != "failed"


def test_lineage_and_provenance_preserved(client, analyst_headers):
    response = client.get("/api/v1/lineage", headers=analyst_headers)
    assert response.status_code == 200
    payload = response.json()
    assert payload["count"] > 0
    sample = payload["sample"][0]
    assert sample["dataset_version_id"]
    assert sample["ingestion_job_id"]
    lineage = sample["lineage"]
    assert lineage["content_hash"]
    assert lineage["source_row"]
    assert lineage["transformations"]

    detail = client.get(f"/api/v1/observations/{sample['id']}", headers=analyst_headers)
    assert detail.status_code == 200
    assert detail.json()["lineage"]["source_row"]


def test_freshness_reports_sources(client, analyst_headers):
    response = client.get("/api/v1/freshness", headers=analyst_headers)
    assert response.status_code == 200
    datasets = response.json()["datasets"]
    assert len(datasets) >= 3
    assert all(
        dataset["status"] in {"current", "stale", "no_data"} for dataset in datasets
    )
    assert all("cadence_days" in dataset for dataset in datasets)
