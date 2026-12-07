"""Idempotent demo bootstrap.

Loads the sample datasets *through the real ingestion pipeline* (so lineage,
validation and provenance are genuine) and creates baseline forecasts if none
exist yet. This keeps the competition demo immediately usable while still
demonstrating the Phase 1 workflow.
"""

from __future__ import annotations

import hashlib
from typing import Any, Iterable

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


def demo_dataset_ids(store) -> set[str]:
    """Datasets that belong to the isolated demonstration scope.

    A dataset is demo data only if it is the seeded synthetic sample (it has a
    ``sample_file`` and ``is_synthetic``). User-registered datasets are never
    included, even if they are synthetic.
    """
    return {
        dataset["id"]
        for dataset in store.all("datasets")
        if dataset.get("is_synthetic") and dataset.get("sample_file")
    }


def observation_dataset_ids(store) -> set[str]:
    """Dataset IDs contributing to the currently stored observations."""
    return {
        str(observation["dataset_id"])
        for observation in store.all("observations")
        if observation.get("dataset_id")
    }


def dataset_scope_key(dataset_ids: Iterable[str] | None) -> str:
    normalized = sorted(
        {str(dataset_id) for dataset_id in (dataset_ids or []) if dataset_id}
    )
    return hashlib.sha256("|".join(normalized).encode("utf-8")).hexdigest()[:16]


def scoped_output_metadata(
    store, dataset_ids: Iterable[str] | None = None
) -> dict[str, Any]:
    """Explicit provenance for derived outputs.

    An output is demo-scoped only when every contributing dataset is a known
    synthetic demo sample. Records without this metadata are treated as
    non-demo and are never removed by a demo reset.
    """
    demo_ids = demo_dataset_ids(store)
    contributing = {
        str(dataset_id)
        for dataset_id in (
            dataset_ids if dataset_ids is not None else observation_dataset_ids(store)
        )
        if dataset_id
    }
    return {
        "dataset_ids": sorted(contributing),
        "scope_key": dataset_scope_key(contributing),
        "demo_scope": bool(contributing and demo_ids and contributing <= demo_ids),
    }


def is_demo_scoped_record(record: dict[str, Any], demo_ids: set[str]) -> bool:
    """Return True only for records with explicit demo ownership."""
    if record.get("demo_scope") is False:
        return False
    if record.get("demo_scope") is True:
        return True
    dataset_ids = {
        str(dataset_id)
        for dataset_id in (record.get("dataset_ids") or [])
        if dataset_id
    }
    return bool(dataset_ids and dataset_ids <= demo_ids)


def ensure_demo_derived_metadata(store) -> int:
    """Backfill explicit scope metadata on legacy demo-only derived records.

    This only runs when every stored observation belongs to a demo dataset, so
    it cannot reclassify an output derived from institutional data.
    """
    demo_ids = demo_dataset_ids(store)
    contributing = observation_dataset_ids(store)
    if not demo_ids or not contributing or not contributing <= demo_ids:
        return 0

    changed = 0
    for table in ("impact_evaluations", "recommendations", "forecast_runs"):
        for record in store.all(table):
            if "demo_scope" in record or "dataset_ids" in record:
                continue
            store.update(
                table,
                record["id"],
                {
                    "dataset_ids": sorted(contributing),
                    "demo_scope": True,
                },
            )
            changed += 1
    return changed


def reset_demo(store, actor: str) -> dict[str, Any]:
    """Clear and rebuild only the isolated demonstration data.

    Never deletes users, organisations, reference data, non-demo datasets,
    observations from non-demo datasets, or audit history.
    """
    started = utc_now()
    demo_ids = demo_dataset_ids(store)
    if not demo_ids:
        raise RuntimeError("No isolated demo datasets found; refusing to reset")
    ensure_demo_derived_metadata(store)

    obs_ids = [
        obs["id"]
        for obs in store.all("observations")
        if obs.get("dataset_id") in demo_ids
    ]
    store.delete_many("observations", obs_ids)

    cleared_batches = 0
    for table in ("dataset_versions", "ingestion_jobs", "quality_issues"):
        ids = [
            record["id"]
            for record in store.all(table)
            if record.get("dataset_id") in demo_ids
        ]
        cleared_batches += store.delete_many(table, ids)

    demo_run_ids = {
        run["id"]
        for run in store.all("forecast_runs")
        if run.get("created_by") == DEMO_ACTOR
    }
    for table in ("forecast_values", "model_evaluations"):
        ids = [
            record["id"]
            for record in store.all(table)
            if record.get("forecast_run_id") in demo_run_ids
        ]
        store.delete_many(table, ids)
    store.delete_many("forecast_runs", demo_run_ids)

    cleared_derived = 0
    for table in ("impact_evaluations", "recommendations"):
        ids = [
            record["id"]
            for record in store.all(table)
            if is_demo_scoped_record(record, demo_ids)
        ]
        cleared_derived += store.delete_many(table, ids)

    for dataset_id in demo_ids:
        store.update(
            "datasets",
            dataset_id,
            {
                "status": "registered",
                "last_ingested_at": None,
                "last_ingestion_job_id": None,
            },
        )

    rebuilt = ensure_demo(store, force_ingest=True, run_forecasts=True)
    summary = {
        "ok": True,
        "started_at": started,
        "completed_at": utc_now(),
        "demo_dataset_ids": sorted(demo_ids),
        "cleared": {
            "observations": len(obs_ids),
            "batches": cleared_batches,
            "forecast_runs": len(demo_run_ids),
            "derived_records": cleared_derived,
        },
        "reloaded": rebuilt.get("totals"),
        "ingested": rebuilt.get("ingested"),
        "forecasts": rebuilt.get("forecasts"),
    }
    store.audit(
        actor,
        "demo.reset",
        "platform",
        None,
        "success",
        {
            "demo_dataset_ids": summary["demo_dataset_ids"],
            "cleared": summary["cleared"],
            "reloaded": summary["reloaded"],
        },
    )
    return summary


def ensure_demo(
    store, force_ingest: bool = False, run_forecasts: bool = True
) -> dict[str, Any]:
    started = utc_now()
    ensure_demo_derived_metadata(store)
    ingested: list[dict[str, Any]] = []
    if force_ingest or store.count("observations") == 0:
        ingested = load_demo_datasets(store)

    forecasts: list[dict[str, Any]] = []
    existing_demo_targets = {
        run.get("target_indicator_code")
        for run in store.all("forecast_runs")
        if run.get("created_by") == DEMO_ACTOR
    }
    missing_targets = [
        target
        for target in ("PRODUCTION_TONNES", "MARKET_PRICE")
        if target not in existing_demo_targets
    ]
    if run_forecasts and store.count("observations") > 0 and missing_targets:
        from app.modules.forecasting.service import ForecastError, create_forecast_run

        for target in missing_targets:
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
