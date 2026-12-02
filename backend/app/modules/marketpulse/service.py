"""MarketPulse intelligence: prices, availability, demand and market gaps.

Comparisons are only made between like-for-like units/currencies. Market-gap
signals expose their inputs and never claim profitability.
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
from app.utils import utc_now


def _search_frame(store, **filters):
    return apply_filters(observations_df(store), **filters)


def _price_change(series: pd.DataFrame, periods: int = 3) -> float | None:
    ordered = series.sort_values("period_ts")
    if len(ordered) < 2:
        return None
    window = ordered.tail(periods)
    first = float(window.iloc[0]["value"])
    last = float(window.iloc[-1]["value"])
    if first == 0:
        return None
    return round((last - first) / first * 100, 2)


def prices(store, **filters) -> dict[str, Any]:
    frame = _search_frame(store, indicators=["MARKET_PRICE"], **filters)
    meta = frame_meta(frame)
    if frame.empty:
        return {
            "available": False,
            "message": "No price observations match the selected filters.",
            "series": [],
            "latest": [],
            "meta": meta,
        }

    latest = latest_per_group(frame, ["market_id", "commodity_id"])
    changes = []
    for (market_id, commodity_id), group in frame.groupby(
        ["market_id", "commodity_id"], dropna=False
    ):
        change = _price_change(group)
        if change is not None:
            changes.append(
                {
                    "market_id": market_id,
                    "commodity_id": commodity_id,
                    "change_pct_last_3_periods": change,
                }
            )

    units = sorted(frame["unit_code"].dropna().unique().tolist())
    latest_records = to_records(latest)
    for record in latest_records:
        record["currency"] = str(record.get("unit_code") or "").split("_")[0] or None
        record["price_type"] = (record.get("attributes") or {}).get("price_type")

    return {
        "available": True,
        "series": series_records(frame),
        "latest": latest_records,
        "changes": changes,
        "comparability": {
            "units_found": units,
            "comparable": len(units) <= 1,
            "note": "Markets are comparable only when unit and currency match. No implicit conversion is applied."
            if len(units) <= 1
            else "Selected data contains multiple price units; explicit normalisation is required before comparison.",
        },
        "meta": meta,
        "notes": [
            "Each price preserves commodity, market, date, unit and currency.",
            "Trend changes use the last three observed periods for the market/commodity.",
        ],
    }


def comparison(
    store,
    commodity_id: str,
    market_ids: list[str] | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
) -> dict[str, Any]:
    markets = market_ids or []
    frame = _search_frame(
        store,
        indicators=["MARKET_PRICE"],
        commodity_id=commodity_id,
        date_from=date_from,
        date_to=date_to,
    )
    if markets:
        frame = frame[frame["market_id"].isin(markets)]
    if frame.empty:
        return {
            "available": False,
            "message": "No comparable price observations found.",
            "rows": [],
        }

    units = sorted(frame["unit_code"].dropna().unique().tolist())
    latest = latest_per_group(frame, ["market_id", "commodity_id"])
    rows = to_records(latest)
    for row in rows:
        row["currency"] = str(row.get("unit_code") or "").split("_")[0] or None
    comparable = len(units) <= 1
    return {
        "available": True,
        "commodity_id": commodity_id,
        "rows": rows,
        "comparability": {
            "units_found": units,
            "comparable": comparable,
            "normalisation_note": "No conversion applied; rows are only comparable when this is true."
            if comparable
            else "Rows use different units/currencies and must not be compared directly.",
        },
        "meta": frame_meta(frame),
    }


def availability(store, **filters) -> dict[str, Any]:
    frame = _search_frame(store, indicators=["AVAILABILITY_TONNES"], **filters)
    return {
        "available": not frame.empty,
        "message": None
        if not frame.empty
        else "No availability observations match the selected filters.",
        "series": series_records(frame),
        "latest": to_records(latest_per_group(frame, ["market_id", "commodity_id"]))
        if not frame.empty
        else [],
        "meta": frame_meta(frame),
        "measurement_note": "Availability is a market-level observation; it is not a national stock figure.",
    }


def demand(store, **filters) -> dict[str, Any]:
    frame = _search_frame(store, indicators=["DEMAND_TONNES"], **filters)
    return {
        "available": not frame.empty,
        "message": None
        if not frame.empty
        else "No demand observations match the selected filters.",
        "series": series_records(frame),
        "latest": to_records(latest_per_group(frame, ["geography_id", "commodity_id"]))
        if not frame.empty
        else [],
        "meta": frame_meta(frame),
        "measurement_note": "Demand is an estimated indicator in the demo data; status_type is preserved.",
    }


def opportunities(store, commodity_id: str = "MAIZE") -> dict[str, Any]:
    availability_frame = _search_frame(
        store, indicators=["AVAILABILITY_TONNES"], commodity_id=commodity_id
    )
    demand_frame = _search_frame(
        store, indicators=["DEMAND_TONNES"], commodity_id=commodity_id
    )

    availability_latest = latest_per_group(
        availability_frame, ["market_id", "geography_id", "commodity_id"]
    )
    availability_by_geo: dict[str, dict] = {}
    if not availability_latest.empty:
        for record in to_records(availability_latest):
            geo = record["geography_id"]
            entry = availability_by_geo.setdefault(
                geo,
                {
                    "geography_name": record.get("geography_name"),
                    "value": 0.0,
                    "markets": [],
                    "periods": set(),
                },
            )
            entry["value"] += float(record["value"])
            entry["markets"].append(record.get("market_name"))
            entry["periods"].add(record.get("observation_period"))

    demand_latest = latest_per_group(demand_frame, ["geography_id", "commodity_id"])
    demand_by_geo = {
        record["geography_id"]: record for record in to_records(demand_latest)
    }

    signals = []
    for geo, demand_record in demand_by_geo.items():
        supply = availability_by_geo.get(geo)
        if supply is None:
            signals.append(
                {
                    "geography_id": geo,
                    "geography_name": demand_record.get("geography_name"),
                    "commodity_id": commodity_id,
                    "status": "insufficient_data",
                    "missing_inputs": ["availability"],
                    "inputs": {"demand": demand_record},
                }
            )
            continue
        demand_value = float(demand_record["value"])
        supply_value = float(supply["value"])
        gap = supply_value - demand_value
        if gap < 0:
            status = "potential_supply_gap"
        elif demand_value and gap / demand_value > 0.2:
            status = "potential_surplus"
        else:
            status = "balanced"
        signals.append(
            {
                "geography_id": geo,
                "geography_name": demand_record.get("geography_name"),
                "commodity_id": commodity_id,
                "commodity_name": demand_record.get("commodity_name"),
                "status": status,
                "gap_tonnes": round(gap, 2),
                "gap_pct_of_demand": round(gap / demand_value * 100, 1)
                if demand_value
                else None,
                "inputs": {
                    "availability": {
                        "value": round(supply_value, 2),
                        "unit": "TONNE",
                        "markets": supply["markets"],
                        "periods": sorted(
                            period for period in supply["periods"] if period
                        ),
                        "source": "Market availability feed",
                    },
                    "demand": {
                        "value": demand_value,
                        "unit": demand_record.get("unit_code"),
                        "period": demand_record.get("observation_period"),
                        "status_type": demand_record.get("status_type"),
                        "source": demand_record.get("source_name"),
                    },
                },
                "rule_basis": "gap = latest availability summed across district markets - latest demand estimate. >20% surplus is flagged for illustration only.",
                "limitations": "This is a potential gap signal, not a profitability or trade opportunity assessment.",
            }
        )

    return {
        "available": bool(signals),
        "commodity_id": commodity_id,
        "signals": signals,
        "rule_basis": "Supply-demand gap from available indicators. Costs, logistics and transaction data are not modelled.",
        "generated_at": utc_now(),
    }


def national_price_trend(store, commodity_id: str = "MAIZE") -> dict[str, Any]:
    frame = _search_frame(store, indicators=["MARKET_PRICE"], commodity_id=commodity_id)
    if frame.empty:
        return {
            "points": [],
            "unit": "ZMW_KG",
            "change_pct": None,
            "meta": frame_meta(frame),
        }
    grouped = frame.groupby("observation_period")["value"].mean().sort_index()
    points = [
        {"period": str(period), "value": round(float(value), 2)}
        for period, value in grouped.items()
    ]
    change_pct = None
    if len(grouped) >= 2:
        window = grouped.tail(3)
        first = float(window.iloc[0])
        last = float(window.iloc[-1])
        if first:
            change_pct = round((last - first) / first * 100, 2)
    return {
        "points": points,
        "unit": "ZMW_KG",
        "change_pct": change_pct,
        "basis": "Mean of market price observations per month. No unit conversion applied.",
        "meta": frame_meta(frame),
    }


def forecast_refs(store, commodity_id: str = "MAIZE") -> dict[str, Any]:
    from app.modules.forecasting.service import latest_forecasts

    return latest_forecasts(store, domain="marketpulse", commodity_id=commodity_id)


def summary(store, commodity_id: str = "MAIZE") -> dict[str, Any]:
    return {
        "domain": "marketpulse",
        "commodity_id": commodity_id,
        "prices": prices(store, commodity_id=commodity_id),
        "availability": availability(store, commodity_id=commodity_id),
        "demand": demand(store, commodity_id=commodity_id),
        "opportunities": opportunities(store, commodity_id=commodity_id),
        "forecasts": forecast_refs(store, commodity_id=commodity_id),
    }
