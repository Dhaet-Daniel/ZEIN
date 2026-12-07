"""FarmChain intelligence: agriculture and food-security analytics.

All outputs are derived from curated observations and carry source, period and
freshness metadata. Actual, projected and forecast values are kept distinct.
Composite food-security indices are intentionally NOT published (see ADR-11);
only component risk signals are returned.
"""

from __future__ import annotations

from typing import Any

import pandas as pd

from app.analytics.common import (
    apply_filters,
    frame_meta,
    latest_per_group,
    observations_df,
    series_records,
    to_records,
)
from app.demo import scoped_output_metadata
from app.utils import new_id, utc_now

PRODUCTION_INDICATORS = ["PRODUCTION_TONNES", "AREA_HA", "YIELD_T_HA"]
WEATHER_INDICATORS = ["RAINFALL_MM", "TEMPERATURE_C"]


def _search_frame(store, **filters):
    return apply_filters(observations_df(store), **filters)


def production(store, **filters) -> dict[str, Any]:
    frame = _search_frame(store, indicators=PRODUCTION_INDICATORS, **filters)
    meta = frame_meta(frame)
    if frame.empty:
        return {
            "available": False,
            "message": "No production observations match the selected filters.",
            "series": [],
            "latest": [],
            "totals": {},
            "meta": meta,
        }

    latest = latest_per_group(
        frame, ["indicator_code", "commodity_id", "geography_id", "status_type"]
    )
    production_rows = frame[frame["indicator_code"] == "PRODUCTION_TONNES"]
    totals = {
        "production_tonnes": float(production_rows["value"].sum()),
        "area_ha": float(frame[frame["indicator_code"] == "AREA_HA"]["value"].sum()),
        "mean_yield_t_ha": float(
            frame[frame["indicator_code"] == "YIELD_T_HA"]["value"].mean()
        )
        if (frame["indicator_code"] == "YIELD_T_HA").any()
        else None,
    }
    return {
        "available": True,
        "series": series_records(frame),
        "latest": series_records(latest),
        "totals": totals,
        "status_breakdown": frame["status_type"].value_counts().to_dict(),
        "meta": meta,
        "notes": [
            "Actual, projected and forecast values are separate states (status_type).",
            "Yield is derived as production_tonnes / area_ha when both are supplied.",
        ],
    }


def weather(store, **filters) -> dict[str, Any]:
    frame = _search_frame(store, indicators=WEATHER_INDICATORS, **filters)
    meta = frame_meta(frame)
    return {
        "available": not frame.empty,
        "message": None
        if not frame.empty
        else "No weather observations match the selected filters.",
        "series": series_records(frame),
        "latest": series_records(
            latest_per_group(frame, ["indicator_code", "geography_id"])
        )
        if not frame.empty
        else [],
        "meta": meta,
    }


def storage(store, **filters) -> dict[str, Any]:
    frame = _search_frame(
        store,
        indicators=["STORAGE_CAPACITY_TONNES", "STORAGE_OCCUPANCY_TONNES"],
        **filters,
    )
    return {
        "available": not frame.empty,
        "message": None
        if not frame.empty
        else "No permitted storage dataset has been integrated, so storage intelligence is not shown.",
        "series": series_records(frame),
        "meta": frame_meta(frame),
    }


def _latest_value_map(frame: pd.DataFrame, keys: list[str]) -> dict[tuple, dict]:
    latest = latest_per_group(frame, keys)
    result: dict[tuple, dict] = {}
    for record in to_records(latest):
        key = tuple(record.get(k) for k in keys)
        result[key] = record
    return result


def _trailing_window(
    frame: pd.DataFrame, group_keys: list[str], months: int = 12
) -> dict[tuple, dict]:
    """Rolling 12-month sums per group (stable supply/demand balance)."""
    if frame.empty:
        return {}
    latest = frame["period_ts"].max()
    window = frame[frame["period_ts"] > latest - pd.DateOffset(months=months)]
    result: dict[tuple, dict] = {}
    for key, group in window.groupby(group_keys, dropna=False):
        result[key] = {
            "value": float(group["value"].sum()),
            "from_period": group["observation_period"].min(),
            "to_period": group["observation_period"].max(),
            "months_included": int(group["observation_period"].nunique()),
        }
    return result


def _name_map(*frames) -> dict[str, str]:
    parts = [
        frame[["geography_id", "geography_name"]] for frame in frames if not frame.empty
    ]
    if not parts:
        return {}
    combined = pd.concat(parts).dropna()
    return (
        combined.drop_duplicates().set_index("geography_id")["geography_name"].to_dict()
    )


def surplus_deficit(
    store, commodity_id: str = "MAIZE", geography_id: str | None = None
) -> dict[str, Any]:
    prod = _search_frame(
        store,
        indicators=["PRODUCTION_TONNES"],
        commodity_id=commodity_id,
        geography_id=geography_id,
        status_types=["actual"],
    )
    demand = _search_frame(
        store,
        indicators=["DEMAND_TONNES"],
        commodity_id=commodity_id,
        geography_id=geography_id,
    )
    prod_map = _trailing_window(prod, ["commodity_id", "geography_id"])
    demand_map = _trailing_window(demand, ["commodity_id", "geography_id"])
    names = _name_map(prod, demand)

    geographies = sorted({key[1] for key in set(prod_map) | set(demand_map) if key[1]})
    prod_meta = frame_meta(prod)
    demand_meta = frame_meta(demand)
    rows = []
    for geo in geographies:
        p = prod_map.get((commodity_id, geo))
        d = demand_map.get((commodity_id, geo))
        missing = []
        if p is None:
            missing.append("production")
        if d is None:
            missing.append("demand")
        if missing:
            rows.append(
                {
                    "geography_id": geo,
                    "geography_name": names.get(geo, geo),
                    "commodity_id": commodity_id,
                    "status": "insufficient_data",
                    "missing_inputs": missing,
                    "balance_tonnes": None,
                    "inputs": {"production": p, "demand": d},
                }
            )
            continue
        supply = float(p["value"])
        need = float(d["value"])
        balance = supply - need
        rows.append(
            {
                "geography_id": geo,
                "geography_name": names.get(geo, geo),
                "commodity_id": commodity_id,
                "commodity_name": commodity_id.title(),
                "status": "surplus"
                if balance > 0
                else ("deficit" if balance < 0 else "balanced"),
                "balance_tonnes": round(balance, 2),
                "supply_coverage_ratio": round(supply / need, 3) if need else None,
                "formula": "balance_tonnes = rolling_12_month_actual_production_tonnes - rolling_12_month_demand_tonnes",
                "inputs": {
                    "production": {
                        "value": supply,
                        "unit": "TONNE",
                        "window": f"{p.get('from_period')}..{p.get('to_period')}",
                        "months_included": p.get("months_included"),
                        "status_type": "actual",
                        "source": ", ".join(prod_meta.get("sources") or []),
                    },
                    "demand": {
                        "value": need,
                        "unit": "TONNE",
                        "window": f"{d.get('from_period')}..{d.get('to_period')}",
                        "months_included": d.get("months_included"),
                        "status_type": "estimated",
                        "source": ", ".join(demand_meta.get("sources") or []),
                    },
                },
                "limitations": "Rolling 12-month district output vs estimated demand. Stocks, trade and post-harvest losses are not included.",
            }
        )

    return {
        "available": bool(rows),
        "commodity_id": commodity_id,
        "rows": rows,
        "rule_basis": "Supply-demand balance uses rolling 12-month actual production minus rolling 12-month demand estimate where both exist. Results are suppressed when an input is missing.",
        "meta": {"production": prod_meta, "demand": demand_meta},
        "generated_at": utc_now(),
    }


def food_security(store, commodity_id: str = "MAIZE") -> dict[str, Any]:
    prod = _search_frame(
        store,
        indicators=["PRODUCTION_TONNES"],
        commodity_id=commodity_id,
        status_types=["actual"],
    )
    demand = _search_frame(
        store, indicators=["DEMAND_TONNES"], commodity_id=commodity_id
    )
    rain = _search_frame(store, indicators=["RAINFALL_MM"])

    prod_map = _trailing_window(prod, ["commodity_id", "geography_id"])
    demand_map = _trailing_window(demand, ["commodity_id", "geography_id"])
    names = _name_map(prod, demand)
    prod_meta = frame_meta(prod)
    demand_meta = frame_meta(demand)

    rain_anomaly: dict[str, dict] = {}
    for geo, group in rain.groupby("geography_id"):
        series = group.sort_values("period_ts")
        if series.empty:
            continue
        latest_year = int(series.iloc[-1]["observation_period"][:4])
        window = series.tail(3)
        calendar_months = set(window["observation_period"].str[5:7])
        history = series[series["period_ts"].dt.year < latest_year]
        history = history[history["observation_period"].str[5:7].isin(calendar_months)]
        if history.empty:
            expected = float(series["value"].mean()) * len(window)
        else:
            expected = float(history["value"].mean()) * len(window)
        actual = float(window["value"].sum())
        if expected > 0:
            rain_anomaly[geo] = {
                "anomaly_pct": round((actual - expected) / expected * 100, 1),
                "actual_mm": round(actual, 1),
                "expected_mm": round(expected, 1),
                "window": f"{window.iloc[0]['observation_period']}..{window.iloc[-1]['observation_period']}",
                "basis": "latest 3 months vs the same calendar months in prior years",
            }

    signals = []
    geographies = sorted({key[1] for key in set(prod_map) | set(demand_map) if key[1]})
    for geo in geographies:
        p = prod_map.get((commodity_id, geo))
        d = demand_map.get((commodity_id, geo))
        rain_info = rain_anomaly.get(geo)
        anomaly = rain_info["anomaly_pct"] if rain_info else None
        missing = []
        if p is None:
            missing.append("production")
        if d is None:
            missing.append("demand")
        if anomaly is None:
            missing.append("rainfall")
        if missing:
            signals.append(
                {
                    "geography_id": geo,
                    "geography_name": names.get(geo, geo),
                    "risk_level": "insufficient_data",
                    "missing_inputs": missing,
                }
            )
            continue
        coverage = float(p["value"]) / float(d["value"]) if float(d["value"]) else None
        reasons = []
        if coverage is not None and coverage < 0.8:
            reasons.append("rolling 12-month supply coverage below 80% of demand")
        elif coverage is not None and coverage < 1.0:
            reasons.append("rolling 12-month supply coverage below demand")
        if anomaly is not None and anomaly < -30:
            reasons.append(
                "rainfall more than 30% below same-calendar-month expectation"
            )
        elif anomaly is not None and anomaly < -15:
            reasons.append(
                "rainfall more than 15% below same-calendar-month expectation"
            )
        if (coverage is not None and coverage < 0.8) or (
            anomaly is not None and anomaly < -30
        ):
            level = "high"
        elif (coverage is not None and coverage < 1.0) or (
            anomaly is not None and anomaly < -15
        ):
            level = "medium"
        else:
            level = "low"
        signals.append(
            {
                "geography_id": geo,
                "geography_name": names.get(geo, geo),
                "commodity_id": commodity_id,
                "risk_level": level,
                "components": {
                    "supply_coverage_ratio": round(coverage, 3)
                    if coverage is not None
                    else None,
                    "rainfall_anomaly_pct": anomaly,
                },
                "reasons": reasons or ["component indicators within expected range"],
                "inputs": {
                    "production": {
                        "value": p.get("value"),
                        "window": f"{p.get('from_period')}..{p.get('to_period')}",
                        "months_included": p.get("months_included"),
                        "source": ", ".join(prod_meta.get("sources") or []),
                    },
                    "demand": {
                        "value": d.get("value"),
                        "window": f"{d.get('from_period')}..{d.get('to_period')}",
                        "months_included": d.get("months_included"),
                        "source": ", ".join(demand_meta.get("sources") or []),
                    },
                    "rainfall": rain_info,
                },
            }
        )

    return {
        "available": bool(signals),
        "commodity_id": commodity_id,
        "signals": signals,
        "composite_index_published": False,
        "methodology_note": (
            "Only component risk signals are shown. A National Food Security Index is not "
            "published because its indicators, weights, thresholds and validation are not "
            "approved (ADR-11)."
        ),
        "rule_basis": "High risk if supply coverage < 80% or rainfall anomaly < -30%; medium if coverage < 100% or anomaly < -15%.",
        "generated_at": utc_now(),
    }


def recommendations(
    store, commodity_id: str = "MAIZE", actor: str = "system"
) -> dict[str, Any]:
    balance = surplus_deficit(store, commodity_id=commodity_id)
    deficits = [row for row in balance["rows"] if row["status"] == "deficit"]
    surpluses = [row for row in balance["rows"] if row["status"] == "surplus"]
    deficits.sort(key=lambda row: row["balance_tonnes"])
    remaining_surplus = {
        row["geography_id"]: float(row["balance_tonnes"]) for row in surpluses
    }

    def province_of(geography_id: str) -> str:
        parts = geography_id.split("-")
        return parts[1] if len(parts) > 2 else geography_id

    scope_metadata = scoped_output_metadata(store)
    options = []
    for deficit in deficits:
        needed = abs(float(deficit["balance_tonnes"]))
        allocations = []
        remaining = needed
        candidates = sorted(
            surpluses,
            key=lambda row: (
                province_of(row["geography_id"])
                == province_of(deficit["geography_id"]),
                remaining_surplus.get(row["geography_id"], 0.0),
            ),
            reverse=True,
        )
        for surplus in candidates:
            if remaining <= 0:
                break
            if surplus["commodity_id"] != deficit["commodity_id"]:
                continue
            available = remaining_surplus.get(surplus["geography_id"], 0.0)
            moved = min(remaining, available)
            if moved <= 0:
                continue
            remaining_surplus[surplus["geography_id"]] = available - moved
            allocations.append(
                {
                    "from_geography_id": surplus["geography_id"],
                    "from_geography_name": surplus["geography_name"],
                    "quantity_tonnes": round(moved, 2),
                    "same_province": province_of(surplus["geography_id"])
                    == province_of(deficit["geography_id"]),
                }
            )
            remaining -= moved
        if not allocations:
            continue
        record = {
            "id": "REC-DIST-"
            + f"{commodity_id}-{deficit['geography_id']}-{scope_metadata['scope_key']}",
            "type": "distribution_option",
            "title": f"Consider reallocating {commodity_id.title()} to {deficit['geography_name']}",
            "domain": "farmchain",
            "status": "proposed",
            "human_review_required": True,
            "problem": f"{deficit['geography_name']} shows a rolling 12-month supply deficit of {needed:.0f} tonnes.",
            "proposed_options": allocations,
            "assumptions": [
                "Rolling 12-month actual production and demand estimates are representative.",
                "Surplus districts can release the indicated quantity.",
            ],
            "constraints_missing": [
                "Logistics and transport cost",
                "Road condition and lead time",
                "Storage capacity and post-harvest losses",
                "Procurement and pricing policy",
            ],
            "evidence": {
                "balance": deficit["balance_tonnes"],
                "inputs": deficit["inputs"],
                "formula": deficit["formula"],
            },
            "limitations": "Decision support only. ZEIN does not instruct commodity movements.",
            "generated_at": utc_now(),
            **scope_metadata,
        }
        store.upsert("recommendations", record)
        options.append(record)

    store.audit(
        actor,
        "farmchain.recommendations.generated",
        "recommendation",
        None,
        "success",
        {"count": len(options)},
    )
    return {
        "available": bool(options),
        "commodity_id": commodity_id,
        "options": options,
        "message": None
        if options
        else "No actionable surplus/deficit reallocation is supportable with current inputs.",
        "human_review_note": "All options require human review and are not operational instructions.",
        "generated_at": utc_now(),
    }


def national_production_trend(store, commodity_id: str = "MAIZE") -> dict[str, Any]:
    frame = _search_frame(
        store,
        indicators=["PRODUCTION_TONNES"],
        commodity_id=commodity_id,
        status_types=["actual"],
    )
    if frame.empty:
        return {"points": [], "unit": "TONNE", "meta": frame_meta(frame)}
    grouped = frame.groupby("observation_period")["value"].sum().sort_index()
    points = [
        {"period": str(period), "value": round(float(value), 2)}
        for period, value in grouped.items()
    ]
    return {
        "points": points,
        "unit": "TONNE",
        "basis": "Sum of district actual production observations per month.",
        "meta": frame_meta(frame),
    }


def forecast_refs(store, commodity_id: str = "MAIZE") -> dict[str, Any]:
    from app.modules.forecasting.service import latest_forecasts

    return latest_forecasts(store, domain="farmchain", commodity_id=commodity_id)


def summary(store, commodity_id: str = "MAIZE") -> dict[str, Any]:
    return {
        "domain": "farmchain",
        "commodity_id": commodity_id,
        "production": production(store, commodity_id=commodity_id),
        "weather": weather(store),
        "food_security": food_security(store, commodity_id=commodity_id),
        "surplus_deficit": surplus_deficit(store, commodity_id=commodity_id),
        "forecasts": forecast_refs(store, commodity_id=commodity_id),
    }
