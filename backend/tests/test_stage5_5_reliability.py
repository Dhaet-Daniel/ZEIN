"""Stage 5.5 reliability: concurrency and controlled fault injection (JSON store)."""

from __future__ import annotations

import threading

import pytest

from app.modules.governance import service
from app.store import get_store


def _upload_bytes(district="Lusaka", month="2032-01", value=10):
    return f"district,month,rainfall_mm\n{district},{month},{value}\n".encode()


def _start_job(client, headers, dataset_id, content, filename="r.csv"):
    return client.post(
        "/api/v1/ingestion-jobs",
        headers=headers,
        data={"dataset_id": dataset_id},
        files={"file": (filename, content, "text/csv")},
    )


def test_concurrent_identical_uploads_do_not_create_duplicate_observations(client, admin_headers):
    # Barrier makes both threads enter ingest_csv around the same time.
    store = get_store()
    real_read = service._read_csv
    barrier = threading.Barrier(2)
    original = service._read_csv

    def gated_read(content):
        df = original(content)
        # only gate the actual data file (has our marker month)
        if any("2032-02" in str(v) for v in df.values.flatten()):
            barrier.wait(timeout=10)
        return df

    content = _upload_bytes(month="2032-02", value=12)
    results = {}

    def worker(name):
        try:
            # call service directly to share same store and patched function
            results[name] = service.ingest_csv(store, actor="admin@zein.gov.zm", dataset_id="DSET-RAINFALL", filename=f"{name}.csv", content=content)
        except Exception as e:
            results[name] = e

    service._read_csv = gated_read
    try:
        t1 = threading.Thread(target=worker, args=("a",))
        t2 = threading.Thread(target=worker, args=("b",))
        t1.start(); t2.start(); t1.join(); t2.join()
    finally:
        service._read_csv = original

    assert not any(isinstance(v, Exception) for v in results.values()), results
    obs = [o for o in store.find("observations", dataset_id="DSET-RAINFALL") if o.get("observation_period") == "2032-02" and o.get("geography_name") == "Lusaka" and o.get("indicator_code") == "RAINFALL_MM"]
    # Expected: exactly one accepted observation total; other upload counted as duplicate/rejected-no-new
    assert len(obs) == 1
    total_accepted = sum(r.get("observations_accepted", 0) for r in results.values())
    total_duplicate = sum(r.get("rows_duplicate", 0) for r in results.values())
    assert total_accepted == 1
    assert total_duplicate == 1


def test_concurrent_different_uploads_persist_both(client, admin_headers):
    store = get_store()
    barrier = threading.Barrier(2)
    original = service._read_csv

    def gated_read(content):
        df = original(content)
        marker = any("2032-03" in str(v) or "2032-04" in str(v) for v in df.values.flatten())
        if marker:
            barrier.wait(timeout=10)
        return df

    contents = {
        "a": _upload_bytes(month="2032-03", value=21),
        "b": _upload_bytes(month="2032-04", value=22),
    }
    results = {}

    def worker(name):
        results[name] = service.ingest_csv(store, actor="admin@zein.gov.zm", dataset_id="DSET-RAINFALL", filename=f"{name}.csv", content=contents[name])

    service._read_csv = gated_read
    try:
        t1 = threading.Thread(target=worker, args=("a",))
        t2 = threading.Thread(target=worker, args=("b",))
        t1.start(); t2.start(); t1.join(); t2.join()
    finally:
        service._read_csv = original

    obs_months = {o.get("observation_period") for o in store.find("observations", dataset_id="DSET-RAINFALL") if o.get("geography_name") == "Lusaka"}
    assert "2032-03" in obs_months
    assert "2032-04" in obs_months
    assert all(r["status"] == "completed" for r in results.values())


def test_failure_during_observation_persistence_leaves_no_partial_observations(client, admin_headers, monkeypatch):
    store = get_store()
    content = _upload_bytes(month="2032-05", value=33)
    real_bulk = store.bulk_insert

    def boom(table, records):
        if table == "observations":
            raise RuntimeError("simulated persistence failure")
        return real_bulk(table, records)

    monkeypatch.setattr(store, "bulk_insert", boom)
    with pytest.raises(RuntimeError):
        service.ingest_csv(store, actor="admin@zein.gov.zm", dataset_id="DSET-RAINFALL", filename="boom.csv", content=content)

    # no partial observations for that period
    obs = [o for o in store.find("observations", dataset_id="DSET-RAINFALL") if o.get("observation_period") == "2032-05" and o.get("geography_name") == "Lusaka"]
    assert obs == []
    # job should not be marked completed-success with accepted rows; either absent failed-marked or clearly not successful
    jobs = [j for j in store.find("ingestion_jobs", dataset_id="DSET-RAINFALL") if j.get("original_filename") == "boom.csv"]
    # Acceptable: job exists but not completed; unacceptable: completed with observations_accepted > 0
    for j in jobs:
        assert j.get("status") != "completed" or j.get("observations_accepted", 0) == 0


def test_failure_during_quality_issue_persistence_does_not_commit_mismatched_state(client, admin_headers, monkeypatch):
    store = get_store()
    # one valid row + one invalid row => will attempt to persist observations and quality issues
    content = b"district,month,rainfall_mm\nLusaka,2032-06,30\nAtlantis,2032-06,30\n"
    real_bulk = store.bulk_insert

    def boom(table, records):
        if table == "quality_issues":
            raise RuntimeError("simulated quality persistence failure")
        return real_bulk(table, records)

    monkeypatch.setattr(store, "bulk_insert", boom)
    with pytest.raises(RuntimeError):
        service.ingest_csv(store, actor="admin@zein.gov.zm", dataset_id="DSET-RAINFALL", filename="qboom.csv", content=content)

    obs = [o for o in store.find("observations", dataset_id="DSET-RAINFALL") if o.get("observation_period") == "2032-06" and o.get("geography_name") == "Lusaka"]
    issues = [i for i in store.find("quality_issues") if i.get("raw_row", {}).get("month") == "2032-06"]
    jobs = [j for j in store.find("ingestion_jobs", dataset_id="DSET-RAINFALL") if j.get("original_filename") == "qboom.csv"]
    # no silent mismatch: either all rolled back (preferred) OR job clearly failed/not committed as success
    for j in jobs:
        assert j.get("status") != "completed"
    # if observations were written but issues failed, that's a defect (partial commit). Assert no partial commit.
    if obs:
        # then issues must also exist; otherwise partial commit
        assert len(issues) > 0


def test_retry_after_interrupted_ingestion_does_not_duplicate(client, admin_headers, monkeypatch):
    store = get_store()
    content = _upload_bytes(month="2032-07", value=44)
    real_bulk = store.bulk_insert
    state = {"failed": False}

    def flaky(table, records):
        if table == "observations" and not state["failed"]:
            state["failed"] = True
            raise RuntimeError("simulated interruption")
        return real_bulk(table, records)

    monkeypatch.setattr(store, "bulk_insert", flaky)
    with pytest.raises(RuntimeError):
        service.ingest_csv(store, actor="admin@zein.gov.zm", dataset_id="DSET-RAINFALL", filename="retry.csv", content=content)

    # retry (no failure)
    monkeypatch.setattr(store, "bulk_insert", real_bulk)
    job2 = service.ingest_csv(store, actor="admin@zein.gov.zm", dataset_id="DSET-RAINFALL", filename="retry.csv", content=content)
    obs = [o for o in store.find("observations", dataset_id="DSET-RAINFALL") if o.get("observation_period") == "2032-07" and o.get("geography_name") == "Lusaka"]
    assert len(obs) == 1
    assert job2["observations_accepted"] == 1


def test_repeated_identical_requests_are_idempotent(client, admin_headers):
    store = get_store()
    content = _upload_bytes(month="2032-08", value=55)
    j1 = service.ingest_csv(store, actor="admin@zein.gov.zm", dataset_id="DSET-RAINFALL", filename="same.csv", content=content)
    j2 = service.ingest_csv(store, actor="admin@zein.gov.zm", dataset_id="DSET-RAINFALL", filename="same.csv", content=content)
    assert j1["observations_accepted"] == 1
    assert j2["observations_accepted"] == 0
    assert j2["rows_duplicate"] == 1
    obs = [o for o in store.find("observations", dataset_id="DSET-RAINFALL") if o.get("observation_period") == "2032-08" and o.get("geography_name") == "Lusaka"]
    assert len(obs) == 1


def test_failure_after_dataset_version_creation_marks_job_failed_without_partial_observations(client, admin_headers, monkeypatch):
    store = get_store()
    content = _upload_bytes(month="2032-09", value=66)
    real_bulk = store.bulk_insert

    def fail_after_version(table, records):
        # simulate crash during observation persistence after version/job already created
        if table == "observations":
            raise RuntimeError("crash after version creation")
        return real_bulk(table, records)

    monkeypatch.setattr(store, "bulk_insert", fail_after_version)
    with pytest.raises(RuntimeError):
        service.ingest_csv(store, actor="admin@zein.gov.zm", dataset_id="DSET-RAINFALL", filename="afterver.csv", content=content)

    jobs = [j for j in store.find("ingestion_jobs", dataset_id="DSET-RAINFALL") if j.get("original_filename") == "afterver.csv"]
    assert jobs
    job = jobs[-1]
    assert job["status"] == "failed"
    assert job.get("observations_accepted", 0) == 0
    # version exists (schema-level), but no observations committed
    versions = [v for v in store.find("dataset_versions", dataset_id="DSET-RAINFALL") if v.get("ingestion_job_id") == job["id"]]
    assert len(versions) == 1
    obs = [o for o in store.find("observations", dataset_id="DSET-RAINFALL") if o.get("observation_period") == "2032-09" and o.get("geography_name") == "Lusaka"]
    assert obs == []


def test_concurrent_dataset_version_creation_produces_unique_versions(client, admin_headers):
    store = get_store()
    barrier = threading.Barrier(2)
    original = service._read_csv

    def gated_read(content):
        df = original(content)
        if any("2032-10" in str(v) or "2032-11" in str(v) for v in df.values.flatten()):
            barrier.wait(timeout=10)
        return df

    contents = {
        "a": _upload_bytes(month="2032-10", value=71),
        "b": _upload_bytes(month="2032-11", value=72),
    }
    results = {}

    def worker(name):
        results[name] = service.ingest_csv(store, actor="admin@zein.gov.zm", dataset_id="DSET-RAINFALL", filename=f"ver-{name}.csv", content=contents[name])

    service._read_csv = gated_read
    try:
        t1 = threading.Thread(target=worker, args=("a",))
        t2 = threading.Thread(target=worker, args=("b",))
        t1.start(); t2.start(); t1.join(); t2.join()
    finally:
        service._read_csv = original

    ver_ids = [r["dataset_version_id"] for r in results.values()]
    assert len(set(ver_ids)) == 2
    versions = [store.get("dataset_versions", vid) for vid in ver_ids]
    assert all(v is not None for v in versions)
    assert versions[0]["dataset_id"] == "DSET-RAINFALL"
    assert versions[1]["dataset_id"] == "DSET-RAINFALL"
    # both jobs completed and linked
    for name, r in results.items():
        assert r["status"] == "completed"
        assert store.get("ingestion_jobs", r["id"])["dataset_version_id"] == r["dataset_version_id"]


def test_failed_job_status_and_counts_remain_consistent(client, admin_headers, monkeypatch):
    store = get_store()
    content = b"district,month,rainfall_mm\nLusaka,2032-12,30\nAtlantis,2032-12,30\n"
    real_bulk = store.bulk_insert

    def boom(table, records):
        if table == "quality_issues":
            raise RuntimeError("boom")
        return real_bulk(table, records)

    monkeypatch.setattr(store, "bulk_insert", boom)
    with pytest.raises(RuntimeError):
        service.ingest_csv(store, actor="admin@zein.gov.zm", dataset_id="DSET-RAINFALL", filename="consistency.csv", content=content)

    job = [j for j in store.find("ingestion_jobs", dataset_id="DSET-RAINFALL") if j.get("original_filename") == "consistency.csv"][-1]
    assert job["status"] == "failed"
    assert job["observations_accepted"] == 0
    assert job["rows_accepted"] == 0
    assert job["completed_at"] is not None
    # no orphan accepted observations
    obs = [o for o in store.find("observations", dataset_id="DSET-RAINFALL") if o.get("observation_period") == "2032-12" and o.get("geography_name") == "Lusaka"]
    assert obs == []
