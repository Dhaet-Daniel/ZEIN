"""Baseline forecasting with time-aware backtesting.

Design constraints from the architecture:
  - compare candidate models against a naive baseline;
  - use time-aware (not random) splits;
  - record model version, parameters, data cutoff and input series hash;
  - publish uncertainty as an interval derived from backtest residuals, never
    as an unsupported "confidence" percentage;
  - do not publish a forecast when data is insufficient.
"""

from __future__ import annotations

import hashlib
import json
import math
from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd

from app.analytics.common import apply_filters, observations_df
from app.utils import utc_now

MIN_POINTS = 12
DEFAULT_TEST_SIZE = 6

AGGREGATION = {
    "MARKET_PRICE": "mean",
    "RAINFALL_MM": "mean",
    "TEMPERATURE_C": "mean",
    "YIELD_T_HA": "mean",
    "INFLATION_PCT": "mean",
}


@dataclass
class Series:
    periods: list[str]
    values: list[float]

    def __len__(self) -> int:
        return len(self.values)

    def hash(self) -> str:
        payload = json.dumps(
            [
                [period, round(value, 6)]
                for period, value in zip(self.periods, self.values)
            ],
            separators=(",", ":"),
        )
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()

    def as_records(self) -> list[dict[str, Any]]:
        return [
            {"period": period, "value": round(float(value), 4)}
            for period, value in zip(self.periods, self.values)
        ]


def build_series(
    store,
    *,
    indicator_code: str,
    commodity_id: str | None = None,
    geography_id: str | None = None,
    market_id: str | None = None,
    status_types: list[str] | None = None,
) -> Series:
    frame = apply_filters(
        observations_df(store),
        indicators=[indicator_code],
        commodity_id=commodity_id,
        geography_id=geography_id,
        market_id=market_id,
        status_types=status_types,
    )
    if frame.empty:
        return Series([], [])
    aggregation = AGGREGATION.get(indicator_code, "sum")
    grouped = frame.groupby("observation_period")["value"].agg(aggregation).sort_index()
    periods = [str(period) for period in grouped.index.tolist()]
    values = [float(value) for value in grouped.values.tolist()]
    return Series(periods, values)


def _next_months(last_period: str, horizon: int) -> list[str]:
    year, month = int(last_period[:4]), int(last_period[5:7])
    result = []
    for offset in range(1, horizon + 1):
        absolute = month + offset
        new_year = year + (absolute - 1) // 12
        new_month = (absolute - 1) % 12 + 1
        result.append(f"{new_year}-{new_month:02d}")
    return result


def forecast_family(
    family: str, values: list[float], horizon: int, params: dict | None = None
) -> list[float]:
    params = params or {}
    if not values:
        return []
    array = np.asarray(values, dtype=float)
    if family == "naive":
        return [float(array[-1])] * horizon
    if family == "moving_average":
        window = int(params.get("window", 3))
        window = max(1, min(window, len(array)))
        level = float(np.mean(array[-window:]))
        return [level] * horizon
    if family == "linear_trend":
        if len(array) < 2:
            return [float(array[-1])] * horizon
        x = np.arange(len(array), dtype=float)
        slope, intercept = np.polyfit(x, array, 1)
        future_x = np.arange(len(array), len(array) + horizon, dtype=float)
        predictions = slope * future_x + intercept
        return [max(0.0, float(value)) for value in predictions]
    raise ValueError(f"Unknown forecast family '{family}'")


def _metrics(actual: np.ndarray, predicted: np.ndarray) -> dict[str, Any]:
    actual = np.asarray(actual, dtype=float)
    predicted = np.asarray(predicted, dtype=float)
    errors = actual - predicted
    mae = float(np.mean(np.abs(errors)))
    rmse = float(math.sqrt(float(np.mean(errors**2))))
    non_zero = actual != 0
    mape = (
        float(np.mean(np.abs(errors[non_zero] / actual[non_zero])) * 100)
        if np.any(non_zero)
        else None
    )
    return {
        "mae": round(mae, 4),
        "rmse": round(rmse, 4),
        "mape": round(mape, 4) if mape is not None else None,
        "n": int(len(actual)),
    }


def backtest(
    family: str,
    series: Series,
    params: dict | None = None,
    test_size: int = DEFAULT_TEST_SIZE,
) -> dict[str, Any]:
    values = series.values
    if len(values) < MIN_POINTS:
        return {
            "status": "insufficient_data",
            "reason": f"At least {MIN_POINTS} observations are required; found {len(values)}.",
        }
    effective_test = min(test_size, max(3, len(values) // 3))
    train = values[:-effective_test]
    test = values[-effective_test:]
    if len(train) < 3:
        return {"status": "insufficient_data", "reason": "Training window too short."}

    predictions = forecast_family(family, train, effective_test, params)
    baseline_predictions = forecast_family("naive", train, effective_test)
    metrics = _metrics(np.asarray(test), np.asarray(predictions))
    baseline_metrics = _metrics(np.asarray(test), np.asarray(baseline_predictions))
    residuals = np.asarray(test, dtype=float) - np.asarray(predictions, dtype=float)
    return {
        "status": "ok",
        "family": family,
        "parameters": params or {},
        "test_size": effective_test,
        "train_size": len(train),
        "test_periods": series.periods[-effective_test:],
        "metrics": metrics,
        "baseline_metrics": baseline_metrics,
        "beats_baseline": metrics["mae"] < baseline_metrics["mae"],
        "residual_std": round(
            float(np.std(residuals, ddof=1)) if len(residuals) > 1 else 0.0, 4
        ),
        "predictions": [round(float(value), 4) for value in predictions],
        "actuals": [round(float(value), 4) for value in test],
    }


def select_model(
    versions: list[dict], series: Series, test_size: int = DEFAULT_TEST_SIZE
) -> dict[str, Any]:
    evaluations = []
    for version in versions:
        evaluation = backtest(
            version["family"], series, version.get("parameters"), test_size
        )
        evaluations.append(
            {
                "model_version_id": version["id"],
                "version": version,
                "evaluation": evaluation,
            }
        )

    usable = [item for item in evaluations if item["evaluation"].get("status") == "ok"]
    if not usable:
        return {
            "status": "insufficient_data",
            "reason": usable[0]["evaluation"]["reason"]
            if usable
            else "No model could be evaluated.",
            "candidates": evaluations,
        }

    naive_ids = {
        item["model_version_id"]
        for item in usable
        if item["version"]["family"] == "naive"
    }
    beating = [item for item in usable if item["evaluation"]["beats_baseline"]]
    pool = (
        beating
        or [item for item in usable if item["model_version_id"] in naive_ids]
        or usable
    )
    pool.sort(key=lambda item: item["evaluation"]["metrics"]["mae"])
    chosen = pool[0]
    reason = (
        "Selected lowest backtest MAE among candidates that beat the naive baseline."
        if beating
        else "No candidate beat the naive baseline; the naive model is used to avoid unjustified complexity."
    )
    return {
        "status": "ok",
        "selected": chosen,
        "reason": reason,
        "candidates": evaluations,
    }


def build_forecast(
    store,
    *,
    target_indicator: str,
    commodity_id: str | None,
    geography_id: str | None,
    horizon: int,
    versions: list[dict],
    model_version_id: str | None = None,
) -> dict[str, Any]:
    status_filter = ["actual"] if target_indicator == "PRODUCTION_TONNES" else None
    series = build_series(
        store,
        indicator_code=target_indicator,
        commodity_id=commodity_id,
        geography_id=geography_id,
        status_types=status_filter,
    )
    if len(series) < MIN_POINTS:
        return {
            "status": "insufficient_data",
            "reason": f"At least {MIN_POINTS} historical observations are required; found {len(series)}.",
            "series": series,
        }

    if model_version_id:
        chosen_version = next(
            (v for v in versions if v["id"] == model_version_id), None
        )
        if chosen_version is None:
            raise ValueError(
                f"Model version '{model_version_id}' is not valid for this target"
            )
        evaluation = backtest(
            chosen_version["family"], series, chosen_version.get("parameters")
        )
        selection = {
            "status": "ok",
            "selected": {
                "model_version_id": chosen_version["id"],
                "version": chosen_version,
                "evaluation": evaluation,
            },
            "reason": "Explicit model version requested.",
            "candidates": [],
        }
    else:
        selection = select_model(versions, series)

    if selection["status"] != "ok":
        return {
            "status": "insufficient_data",
            "reason": selection["reason"],
            "series": series,
            "selection": selection,
        }

    chosen = selection["selected"]
    version = chosen["version"]
    evaluation = chosen["evaluation"]
    horizon_values = forecast_family(
        version["family"], series.values, horizon, version.get("parameters")
    )
    future_periods = _next_months(series.periods[-1], horizon)
    rmse = float(evaluation["metrics"]["rmse"])
    interval = 1.96 * rmse

    values = []
    for period, point in zip(future_periods, horizon_values):
        lower = max(0.0, point - interval)
        upper = point + interval
        values.append(
            {
                "period": period,
                "value": round(float(point), 4),
                "lower_bound": round(float(lower), 4),
                "upper_bound": round(float(upper), 4),
            }
        )

    limitations = [
        "Synthetic demonstration series; not official statistics.",
        "Interval is point estimate +/- 1.96 x backtest RMSE, not a calibrated probability.",
    ]
    if not evaluation.get("beats_baseline") and version["family"] != "naive":
        limitations.append(
            "Selected model did not beat the naive baseline on the holdout."
        )

    return {
        "status": "completed",
        "series": series,
        "selection": selection,
        "selected_version": version,
        "evaluation": evaluation,
        "values": values,
        "future_periods": future_periods,
        "data_cutoff": _cutoff(series.periods[-1]),
        "limitations": limitations,
        "input_series_hash": series.hash(),
        "interval_basis": "point +/- 1.96 * backtest RMSE",
    }


def _cutoff(last_period: str) -> str:
    year, month = int(last_period[:4]), int(last_period[5:7])
    next_month = month % 12 + 1
    next_year = year + (1 if month == 12 else 0)
    return f"{next_year}-{next_month:02d}-01T00:00:00Z"


def series_snapshot(series: Series) -> list[dict[str, Any]]:
    return series.as_records()
