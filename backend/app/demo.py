"""Idempotent demo bootstrap.

Loads the sample datasets *through the real ingestion pipeline* (so lineage,
validation and provenance are genuine) and creates baseline forecasts if none
exist yet. This keeps the competition demo immediately usable while still
demonstrating the Phase 1 workflow.
"""

from __future__ import annotations

from typing import Any

from app.config import settings
from app.modules.governance.service import IngestionError, ingest_csv
from app.utils import utc_now

DEMO_ACTOR = "system:demo-loader"


def load_demo_datasets(store, actor: str = DEMO_ACTOR) -> list[dict[str, Any]]:
    results = []
    for dataset in store.all("datasets"):
        sample_file = dataset.get("sample_file")
        if not sample_file:
            continue
        path = settings.demo_datasets_dir / sample_file
        if not path.exists():
            results.append(
                {
                    "dataset_id": dataset["id"],
                    "status": "skipped",
                    "reason": f"Sample file not found: {path}",
                }
            )
            continue
        try:
            job = ingest_csv(
                store,
                actor=actor,
                dataset_id=dataset["id"],
                filename=sample_file,
                content=path.read_bytes(),
            )
            results.append(job)
        except IngestionError as exc:
            results.append(
                {"dataset_id": dataset["id"], "status": "failed", "reason": str(exc)}
            )
    return results


def ensure_demo(
    store, force_ingest: bool = False, run_forecasts: bool = True
) -> dict[str, Any]:
    started = utc_now()
    ingested: list[dict[str, Any]] = []
    if force_ingest or store.count("observations") == 0:
        ingested = load_demo_datasets(store)

    forecasts: list[dict[str, Any]] = []
    if (
        run_forecasts
        and store.count("forecast_runs") == 0
        and store.count("observations") > 0
    ):
        from app.modules.forecasting.service import ForecastError, create_forecast_run

        for target in ("PRODUCTION_TONNES", "MARKET_PRICE"):
            try:
                run = create_forecast_run(
                    store,
                    DEMO_ACTOR,
                    {
                        "target_code": target,
                        "commodity_id": "MAIZE",
                        "horizon_months": 6,
                    },
                )
                forecasts.append(
                    {
                        "target": target,
                        "status": run.get("status"),
                        "forecast_run_id": run.get("id"),
                    }
                )
            except ForecastError as exc:
                forecasts.append(
                    {"target": target, "status": "failed", "reason": str(exc)}
                )

    if store.count("observations") > 0:
        from app.modules.ere import service as ere_service

        try:
            ere_service.impacts(store, commodity_id="MAIZE")
        except Exception:  # noqa: BLE001 - demo bootstrap must not crash the app
            pass

    return {
        "ok": True,
        "started_at": started,
        "completed_at": utc_now(),
        "ingested": [
            {
                "dataset_id": job.get("dataset_id"),
                "job_id": job.get("id"),
                "status": job.get("status"),
                "rows_accepted": job.get("rows_accepted"),
                "rows_rejected": job.get("rows_rejected"),
                "rows_duplicate": job.get("rows_duplicate"),
                "observations_accepted": job.get("observations_accepted"),
                "error_summary": job.get("error_summary"),
            }
            for job in ingested
        ],
        "forecasts": forecasts,
        "totals": {
            "observations": store.count("observations"),
            "datasets": store.count("datasets"),
            "ingestion_jobs": store.count("ingestion_jobs"),
            "forecast_runs": store.count("forecast_runs"),
        },
    }
