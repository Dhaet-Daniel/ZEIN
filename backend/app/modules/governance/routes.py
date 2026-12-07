"""Data integration & governance API: registry, ingestion, validation, lineage."""

from __future__ import annotations

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile

from app.modules.governance import service
from app.schemas import DatasetCreate, SourceCreate
from app.scoping import build_scoped_store
from app.security import (
    READ_GOVERNANCE,
    READ_INTEL,
    SUBMIT_DATA,
    WRITE_GOVERNANCE,
    assert_dataset_access,
    get_current_user,
    require_roles,
)
from app.store import Store, get_store

router = APIRouter(tags=["data-integration"])

MAX_UPLOAD_BYTES = 10 * 1024 * 1024


@router.get("/schemas")
def schemas(_: dict = Depends(get_current_user)) -> dict:
    return {"schemas": service.schema_catalogue()}


@router.post("/demo/load", status_code=201)
def load_demo(
    force: bool = Query(
        False, description="Re-ingest even if observations already exist"
    ),
    store: Store = Depends(get_store),
    user: dict = Depends(require_roles("admin")),
) -> dict:
    from app.demo import ensure_demo

    result = ensure_demo(store, force_ingest=force)
    store.audit(
        user["email"], "demo.load", "platform", None, "success", {"force": force}
    )
    return result


@router.post("/demo/reset", status_code=200)
def reset_demo(
    store: Store = Depends(get_store),
    user: dict = Depends(require_roles("admin")),
) -> dict:
    from app.demo import reset_demo as _reset_demo

    try:
        return _reset_demo(store, user["email"])
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(
            status_code=400,
            detail={"code": "DEMO_RESET_FAILED", "message": str(exc)},
        )


@router.get("/data-sources")
def list_sources(
    store: Store = Depends(get_store),
    user: dict = Depends(require_roles(*READ_GOVERNANCE)),
) -> dict:
    return {"sources": build_scoped_store(store, user).all("data_sources")}


@router.post("/data-sources", status_code=201)
def create_source(
    payload: SourceCreate,
    store: Store = Depends(get_store),
    user: dict = Depends(require_roles(*WRITE_GOVERNANCE)),
) -> dict:
    # Never trust a client-supplied organisation for institutional users.
    if user.get("role") != "admin":
        payload.organization_code = user.get("organization_code")
    elif payload.organization_code and not store.get(
        "organizations", payload.organization_code
    ):
        raise HTTPException(
            status_code=400,
            detail={
                "code": "UNKNOWN_ORGANIZATION",
                "message": "organization_code is not registered",
            },
        )
    try:
        return service.register_source(store, user["email"], payload.model_dump())
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(
            status_code=400,
            detail={"code": "SOURCE_REGISTRATION_FAILED", "message": str(exc)},
        )


@router.get("/datasets")
def list_datasets(
    store: Store = Depends(get_store),
    user: dict = Depends(require_roles(*READ_GOVERNANCE)),
) -> dict:
    scoped = build_scoped_store(store, user)
    datasets = scoped.all("datasets")
    for dataset in datasets:
        dataset["observation_count"] = scoped.count(
            "observations", dataset_id=dataset["id"]
        )
        dataset["latest_version"] = (
            sorted(
                scoped.find("dataset_versions", dataset_id=dataset["id"]),
                key=lambda version: version.get("created_at") or "",
                reverse=True,
            )
            or [None]
        )[0]
    return {"datasets": datasets}


@router.post("/datasets", status_code=201)
def create_dataset(
    payload: DatasetCreate,
    store: Store = Depends(get_store),
    user: dict = Depends(require_roles(*WRITE_GOVERNANCE)),
) -> dict:
    source = store.get("data_sources", payload.source_id)
    if not source:
        raise HTTPException(status_code=400, detail="Source does not exist")
    if user.get("role") != "admin" and source.get("organization_code") != user.get(
        "organization_code"
    ):
        raise HTTPException(
            status_code=403,
            detail={
                "code": "SOURCE_ACCESS_DENIED",
                "message": "You may only register datasets for your own organisation's sources",
            },
        )
    try:
        return service.register_dataset(store, user["email"], payload.model_dump())
    except service.IngestionError as exc:
        raise HTTPException(
            status_code=400,
            detail={"code": "DATASET_REGISTRATION_FAILED", "message": str(exc)},
        )


@router.get("/datasets/{dataset_id}")
def get_dataset(
    dataset_id: str,
    store: Store = Depends(get_store),
    user: dict = Depends(require_roles(*READ_GOVERNANCE)),
) -> dict:
    dataset = assert_dataset_access(store, user, dataset_id, action="read")
    dataset["versions"] = store.find("dataset_versions", dataset_id=dataset_id)
    dataset["observation_count"] = store.count("observations", dataset_id=dataset_id)
    return dataset


@router.get("/ingestion-jobs")
def list_jobs(
    store: Store = Depends(get_store),
    user: dict = Depends(require_roles(*READ_GOVERNANCE)),
) -> dict:
    jobs = build_scoped_store(store, user).all("ingestion_jobs")
    jobs.sort(key=lambda job: job.get("started_at") or "", reverse=True)
    return {"jobs": jobs, "count": len(jobs)}


@router.post("/ingestion-jobs", status_code=201)
async def submit_ingestion(
    dataset_id: str = Form(...),
    file: UploadFile = File(...),
    store: Store = Depends(get_store),
    user: dict = Depends(require_roles(*SUBMIT_DATA)),
) -> dict:
    assert_dataset_access(store, user, dataset_id, action="submit")
    filename = file.filename or "upload.csv"
    if not filename.lower().endswith(".csv"):
        raise HTTPException(
            status_code=400,
            detail={
                "code": "UNSUPPORTED_FILE_TYPE",
                "message": "Only CSV uploads are supported in the MVP.",
            },
        )
    content = await file.read()
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=400,
            detail={
                "code": "FILE_TOO_LARGE",
                "message": "Upload exceeds the 10 MB MVP limit.",
            },
        )
    if not content:
        raise HTTPException(
            status_code=400,
            detail={"code": "EMPTY_FILE", "message": "Uploaded file is empty."},
        )
    try:
        return service.ingest_csv(
            store,
            actor=user["email"],
            dataset_id=dataset_id,
            filename=filename,
            content=content,
        )
    except service.IngestionError as exc:
        raise HTTPException(
            status_code=400, detail={"code": "INGESTION_FAILED", "message": str(exc)}
        )


@router.get("/ingestion-jobs/{job_id}")
def get_job(
    job_id: str,
    store: Store = Depends(get_store),
    user: dict = Depends(require_roles(*READ_GOVERNANCE)),
) -> dict:
    job = store.get("ingestion_jobs", job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Ingestion job not found")
    assert_dataset_access(store, user, job.get("dataset_id"), action="read")
    job["quality_issues"] = store.find("quality_issues", ingestion_job_id=job_id)
    job["dataset_version"] = store.get(
        "dataset_versions", job.get("dataset_version_id")
    )
    return job


@router.get("/quality-issues")
def list_quality_issues(
    job_id: str | None = Query(None),
    dataset_id: str | None = Query(None),
    severity: str | None = Query(None),
    status: str | None = Query(None),
    limit: int = Query(200, ge=1, le=1000),
    store: Store = Depends(get_store),
    user: dict = Depends(require_roles(*READ_GOVERNANCE)),
) -> dict:
    if dataset_id:
        assert_dataset_access(store, user, dataset_id, action="read")
    issues = build_scoped_store(store, user).all("quality_issues")
    if job_id:
        issues = [issue for issue in issues if issue.get("ingestion_job_id") == job_id]
    if dataset_id:
        issues = [issue for issue in issues if issue.get("dataset_id") == dataset_id]
    if severity:
        issues = [issue for issue in issues if issue.get("severity") == severity]
    if status:
        issues = [issue for issue in issues if issue.get("status") == status]
    issues.sort(key=lambda issue: issue.get("created_at") or "", reverse=True)
    return {
        "issues": issues[:limit],
        "count": len(issues),
        "counts_by_severity": {
            "error": sum(1 for issue in issues if issue.get("severity") == "error"),
            "warning": sum(1 for issue in issues if issue.get("severity") == "warning"),
        },
    }


@router.get("/audit-events")
def audit_events(
    limit: int = Query(200, ge=1, le=1000),
    action: str | None = Query(None),
    resource_type: str | None = Query(None),
    store: Store = Depends(get_store),
    _: dict = Depends(require_roles("admin", "auditor")),
) -> dict:
    events = store.all("audit_events")
    if action:
        events = [event for event in events if event.get("action") == action]
    if resource_type:
        events = [
            event for event in events if event.get("resource_type") == resource_type
        ]
    events.sort(key=lambda event: event.get("created_at") or "", reverse=True)
    return {"events": events[:limit], "count": len(events)}


@router.get("/freshness")
def freshness(
    store: Store = Depends(get_store),
    user: dict = Depends(require_roles(*READ_INTEL)),
) -> dict:
    return {"datasets": service.dataset_freshness(build_scoped_store(store, user))}


@router.get("/observations/{observation_id}")
def observation_lineage(
    observation_id: str,
    store: Store = Depends(get_store),
    user: dict = Depends(require_roles(*READ_INTEL)),
) -> dict:
    observation = store.get("observations", observation_id)
    if not observation:
        raise HTTPException(status_code=404, detail="Observation not found")
    assert_dataset_access(store, user, observation.get("dataset_id"), action="read")
    job = store.get("ingestion_jobs", observation.get("ingestion_job_id"))
    version = store.get("dataset_versions", observation.get("dataset_version_id"))
    return {
        "observation": observation,
        "lineage": observation.get("lineage"),
        "ingestion_job": job,
        "dataset_version": version,
    }


@router.get("/lineage")
def lineage(
    dataset_id: str | None = Query(None),
    job_id: str | None = Query(None),
    limit: int = Query(20, ge=1, le=200),
    store: Store = Depends(get_store),
    user: dict = Depends(require_roles(*READ_INTEL)),
) -> dict:
    if dataset_id:
        assert_dataset_access(store, user, dataset_id, action="read")
    observations = build_scoped_store(store, user).all("observations")
    if dataset_id:
        observations = [
            obs for obs in observations if obs.get("dataset_id") == dataset_id
        ]
    if job_id:
        observations = [
            obs for obs in observations if obs.get("ingestion_job_id") == job_id
        ]
    observations.sort(key=lambda obs: obs.get("ingested_at") or "", reverse=True)
    return {
        "count": len(observations),
        "sample": observations[:limit],
        "provenance_note": "Each observation records source, dataset, dataset version, ingestion job, raw row and transformations.",
    }
