"""Forecasting Engine service: versioned runs, evaluation and retrieval."""

from __future__ import annotations

from typing import Any

from app.analytics.forecasting import build_forecast, series_snapshot
from app.demo import scoped_output_metadata
from app.utils import new_id, utc_now

TARGET_TO_DEFINITION = {
    "PRODUCTION_TONNES": "MDEF-PROD",
    "MARKET_PRICE": "MDEF-PRICE",
}

ALLOWED_HORIZONS = range(1, 25)


class ForecastError(Exception):
    pass


def get_models(store) -> dict[str, Any]:
    definitions = store.all("model_definitions")
    versions = store.all("model_versions")
    for definition in definitions:
        definition["versions"] = [
            v for v in versions if v["model_definition_id"] == definition["id"]
        ]
    return {"definitions": definitions, "targets": list(TARGET_TO_DEFINITION)}


def _forecast_dataset_ids(
    store, target: str, commodity_id: str, geography_id: str | None
) -> set[str]:
    dataset_ids: set[str] = set()
    for observation in store.all("observations"):
        if observation.get("indicator_code") != target:
            continue
        if commodity_id and observation.get("commodity_id") != commodity_id:
            continue
        if geography_id and observation.get("geography_id") != geography_id:
            continue
        if target == "PRODUCTION_TONNES" and observation.get("status_type") != "actual":
            continue
        dataset_id = observation.get("dataset_id")
        if dataset_id:
            dataset_ids.add(str(dataset_id))
    return dataset_ids


def _serialise_run(store, run: dict, include_values: bool = True) -> dict[str, Any]:
    result = dict(run)
    if include_values:
        result["values"] = store.find("forecast_values", forecast_run_id=run["id"])
        evaluations = store.find("model_evaluations", forecast_run_id=run["id"])
        result["evaluation"] = evaluations[0] if evaluations else None
    commodity = store.get("commodities", run.get("commodity_id"))
    result["commodity_name"] = commodity.get("name") if commodity else None
    if run.get("geography_id"):
        geography = store.get("geographies", run["geography_id"])
        result["geography_name"] = geography.get("name") if geography else None
    else:
        result["geography_name"] = "Zambia (national)"
    return result


def create_forecast_run(store, actor: str, payload: dict) -> dict[str, Any]:
    target = payload.get("target_code")
    if target not in TARGET_TO_DEFINITION:
        raise ForecastError(
            f"target_code must be one of {sorted(TARGET_TO_DEFINITION)}"
        )

    raw_horizon = payload.get("horizon_months", 6)
    if raw_horizon is None or isinstance(raw_horizon, bool) or not isinstance(raw_horizon, (int, float)):
        raise ForecastError("horizon_months must be an integer between 1 and 24")
    horizon = int(raw_horizon)
    if horizon != raw_horizon or horizon not in ALLOWED_HORIZONS:
        raise ForecastError("horizon_months must be between 1 and 24")

    commodity_id = payload.get("commodity_id") or "MAIZE"
    if not store.get("commodities", commodity_id):
        raise ForecastError(f"Unknown commodity '{commodity_id}'")
    geography_id = payload.get("geography_id")
    if geography_id and not store.get("geographies", geography_id):
        raise ForecastError(f"Unknown geography '{geography_id}'")

    definition = store.get("model_definitions", TARGET_TO_DEFINITION[target])
    if not definition:
        raise ForecastError("Model definition not found for target")
    versions = store.find("model_versions", model_definition_id=definition["id"])
    if not versions:
        raise ForecastError("No approved model versions are available for this target")

    model_version_id = payload.get("model_version_id")
    result = build_forecast(
        store,
        target_indicator=target,
        commodity_id=commodity_id,
        geography_id=geography_id,
        horizon=horizon,
        versions=versions,
        model_version_id=model_version_id,
    )

    run_id = new_id("fr")
    now = utc_now()
    indicator = store.get("indicators", target) or {}
    base_run = {
        "id": run_id,
        "job_type": "forecast_run",
        "domain": definition["domain"],
        "target_indicator_code": target,
        "target_name": indicator.get("name", target),
        "commodity_id": commodity_id,
        "geography_id": geography_id,
        "model_definition_id": definition["id"],
        "horizon_months": horizon,
        "generated_at": now,
        "created_by": actor,
        "unit_code": indicator.get("unit_code"),
        **scoped_output_metadata(
            store,
            _forecast_dataset_ids(store, target, commodity_id, geography_id),
        ),
    }

    if result["status"] != "completed":
        run = store.insert(
            "forecast_runs",
            {
                **base_run,
                "model_version_id": None,
                "model_family": None,
                "parameters": {},
                "status": "insufficient_data",
                "data_cutoff": None,
                "input_series_hash": result.get("series").hash()
                if result.get("series")
                else None,
                "input_series": series_snapshot(result["series"])
                if result.get("series")
                else [],
                "limitations": [result.get("reason", "Insufficient data")],
                "error_summary": result.get("reason"),
                "selection_reason": None,
                "interval_basis": None,
            },
        )
        store.audit(
            actor,
            "forecast.insufficient_data",
            "forecast_run",
            run_id,
            "failure",
            {"target": target},
        )
        return _serialise_run(store, run)

    version = result["selected_version"]
    evaluation = result["evaluation"]
    run = store.insert(
        "forecast_runs",
        {
            **base_run,
            "model_version_id": version["id"],
            "model_family": version["family"],
            "parameters": version.get("parameters", {}),
            "status": "completed",
            "data_cutoff": result["data_cutoff"],
            "input_series_hash": result["input_series_hash"],
            "input_series": series_snapshot(result["series"]),
            "selection_reason": result["selection"]["reason"],
            "limitations": result["limitations"],
            "interval_basis": result["interval_basis"],
            "error_summary": None,
        },
    )

    values = []
    for index, value in enumerate(result["values"], start=1):
        values.append(
            {
                "id": new_id("fv"),
                "forecast_run_id": run_id,
                "target_indicator_code": target,
                "geography_id": geography_id,
                "commodity_id": commodity_id,
                "horizon_index": index,
                "period": value["period"],
                "value": value["value"],
                "lower_bound": value["lower_bound"],
                "upper_bound": value["upper_bound"],
                "unit_code": indicator.get("unit_code"),
            }
        )
    store.bulk_insert("forecast_values", values)

    candidates = [
        {
            "model_version_id": candidate["model_version_id"],
            "family": candidate["version"]["family"],
            "metrics": candidate["evaluation"].get("metrics"),
            "baseline_metrics": candidate["evaluation"].get("baseline_metrics"),
            "beats_baseline": candidate["evaluation"].get("beats_baseline"),
        }
        for candidate in result["selection"].get("candidates", [])
    ]
    store.insert(
        "model_evaluations",
        {
            "id": new_id("mev"),
            "forecast_run_id": run_id,
            "model_version_id": version["id"],
            "target_indicator_code": target,
            "family": version["family"],
            "metrics": evaluation["metrics"],
            "baseline_metrics": evaluation["baseline_metrics"],
            "beats_baseline": evaluation["beats_baseline"],
            "test_size": evaluation["test_size"],
            "train_size": evaluation["train_size"],
            "test_periods": evaluation["test_periods"],
            "residual_std": evaluation["residual_std"],
            "predictions": evaluation["predictions"],
            "actuals": evaluation["actuals"],
            "candidates": candidates,
            "created_at": now,
        },
    )
    store.audit(
        actor,
        "forecast.completed",
        "forecast_run",
        run_id,
        "success",
        {
            "target": target,
            "model_version_id": version["id"],
            "data_cutoff": result["data_cutoff"],
            "mae": evaluation["metrics"]["mae"],
        },
    )
    return _serialise_run(store, run)


def get_run(store, run_id: str) -> dict[str, Any] | None:
    run = store.get("forecast_runs", run_id)
    if not run:
        return None
    serialised = _serialise_run(store, run)
    definition = store.get("model_definitions", run.get("model_definition_id"))
    version = store.get("model_versions", run.get("model_version_id"))
    serialised["model_definition"] = definition
    serialised["model_version"] = version
    return serialised


def list_runs(
    store,
    domain: str | None = None,
    commodity_id: str | None = None,
    target: str | None = None,
) -> dict[str, Any]:
    runs = store.all("forecast_runs")
    if domain:
        runs = [run for run in runs if run.get("domain") == domain]
    if commodity_id:
        runs = [run for run in runs if run.get("commodity_id") == commodity_id]
    if target:
        runs = [run for run in runs if run.get("target_indicator_code") == target]
    runs.sort(key=lambda run: run.get("generated_at") or "", reverse=True)
    return {
        "runs": [_serialise_run(store, run, include_values=False) for run in runs],
        "count": len(runs),
    }


def latest_forecasts(
    store, domain: str | None = None, commodity_id: str | None = None
) -> dict[str, Any]:
    runs = store.all("forecast_runs")
    completed = [run for run in runs if run.get("status") == "completed"]
    if domain:
        completed = [run for run in completed if run.get("domain") == domain]
    if commodity_id:
        completed = [
            run for run in completed if run.get("commodity_id") == commodity_id
        ]
    completed.sort(key=lambda run: run.get("generated_at") or "", reverse=True)

    latest: dict[tuple, dict] = {}
    for run in completed:
        key = (
            run.get("domain"),
            run.get("target_indicator_code"),
            run.get("commodity_id"),
            run.get("geography_id"),
        )
        if key not in latest:
            latest[key] = run

    return {
        "available": bool(latest),
        "runs": [_serialise_run(store, run) for run in latest.values()],
        "count": len(latest),
        "as_of": utc_now(),
    }
