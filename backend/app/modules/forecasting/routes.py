"""Forecasting Engine REST endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query

from app.modules.forecasting import service
from app.schemas import ForecastJobRequest
from app.security import MODEL_WRITE, READ_INTEL, require_roles
from app.scoping import get_scoped_store

router = APIRouter(tags=["forecasting"])


@router.get("/forecast/models")
def models(
    store = Depends(get_scoped_store),
    _: dict = Depends(require_roles(*READ_INTEL)),
) -> dict:
    return service.get_models(store)


@router.post("/forecast-jobs", status_code=201)
def create_forecast_job(
    payload: ForecastJobRequest,
    store = Depends(get_scoped_store),
    user: dict = Depends(require_roles(*MODEL_WRITE)),
) -> dict:
    try:
        run = service.create_forecast_run(store, user["email"], payload.model_dump())
    except service.ForecastError as exc:
        raise HTTPException(
            status_code=400,
            detail={"code": "FORECAST_JOB_INVALID", "message": str(exc)},
        )
    return {
        "job_id": run["id"],
        "status": run["status"],
        "forecast_run_id": run["id"],
        "run": run,
    }


@router.get("/forecast-jobs/{job_id}")
def get_forecast_job(
    job_id: str,
    store = Depends(get_scoped_store),
    _: dict = Depends(require_roles(*READ_INTEL)),
) -> dict:
    run = service.get_run(store, job_id)
    if not run:
        raise HTTPException(status_code=404, detail="Forecast job not found")
    return {"job_id": job_id, "status": run.get("status"), "run": run}


@router.get("/forecasts")
def list_forecasts(
    domain: str | None = Query(None),
    commodity_id: str | None = Query(None),
    target: str | None = Query(None),
    store = Depends(get_scoped_store),
    _: dict = Depends(require_roles(*READ_INTEL)),
) -> dict:
    return service.list_runs(
        store, domain=domain, commodity_id=commodity_id, target=target
    )


@router.get("/forecasts/{run_id}")
def get_forecast(
    run_id: str,
    store = Depends(get_scoped_store),
    _: dict = Depends(require_roles(*READ_INTEL)),
) -> dict:
    run = service.get_run(store, run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Forecast run not found")
    return run


@router.get("/forecasts/{run_id}/evaluation")
def get_forecast_evaluation(
    run_id: str,
    store = Depends(get_scoped_store),
    _: dict = Depends(require_roles(*READ_INTEL)),
) -> dict:
    run = service.get_run(store, run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Forecast run not found")
    return {
        "forecast_run_id": run_id,
        "status": run.get("status"),
        "evaluation": run.get("evaluation"),
        "model_version": run.get("model_version"),
        "data_cutoff": run.get("data_cutoff"),
        "input_series_hash": run.get("input_series_hash"),
        "limitations": run.get("limitations"),
    }
