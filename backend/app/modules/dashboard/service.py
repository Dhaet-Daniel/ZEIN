"""Government Dashboard aggregation.

This module MUST NOT contain economic business rules. It only composes outputs
that the FarmChain, MarketPulse, ERE, Forecasting and Governance services have
already produced, and assembles presenter-friendly payloads.
"""

from __future__ import annotations

from typing import Any

from app.modules.ere import service as ere_service
from app.modules.farmchain import service as farmchain_service
from app.modules.forecasting import service as forecasting_service
from app.modules.governance import service as governance_service
from app.modules.marketpulse import service as marketpulse_service
from app.utils import utc_now

SEVERITY_ORDER = {"high": 0, "warning": 1, "info": 2}


def freshness(store) -> dict[str, Any]:
    datasets = governance_service.dataset_freshness(store)
    current = [d for d in datasets if d["status"] == "current"]
    return {
        "datasets": datasets,
        "summary": {
            "total": len(datasets),
            "current": len(current),
            "stale": sum(1 for d in datasets if d["status"] == "stale"),
            "no_data": sum(1 for d in datasets if d["status"] == "no_data"),
        },
        "as_of": utc_now(),
    }


def alerts(store, commodity_id: str = "MAIZE") -> dict[str, Any]:
    items: list[dict] = []

    for dataset in governance_service.dataset_freshness(store):
        if dataset["status"] == "stale":
            items.append(
                {
                    "id": f"ALERT-STALE-{dataset['dataset_id']}",
                    "severity": "warning",
                    "domain": "governance",
                    "title": f"Stale source: {dataset['dataset_name']}",
                    "message": f"No update for {dataset['staleness_days']} days (cadence {dataset['cadence_days']} days).",
                    "evidence": {
                        "dataset_id": dataset["dataset_id"],
                        "last_ingested_at": dataset["last_ingested_at"],
                    },
                }
            )
        elif dataset["status"] == "no_data":
            items.append(
                {
                    "id": f"ALERT-NODATA-{dataset['dataset_id']}",
                    "severity": "info",
                    "domain": "governance",
                    "title": f"No data yet: {dataset['dataset_name']}",
                    "message": "This dataset is registered but has no accepted observations.",
                    "evidence": {"dataset_id": dataset["dataset_id"]},
                }
            )

    for job in store.all("ingestion_jobs"):
        if job.get("status") == "failed":
            items.append(
                {
                    "id": f"ALERT-INGEST-{job['id']}",
                    "severity": "high",
                    "domain": "governance",
                    "title": f"Ingestion failed for {job.get('dataset_name')}",
                    "message": job.get("error_summary")
                    or "See ingestion job for details.",
                    "evidence": {"ingestion_job_id": job["id"]},
                }
            )

    food = farmchain_service.food_security(store, commodity_id=commodity_id)
    for signal in food.get("signals", []):
        if signal.get("risk_level") == "high":
            items.append(
                {
                    "id": f"ALERT-FOOD-{signal['geography_id']}",
                    "severity": "high",
                    "domain": "farmchain",
                    "title": f"Food-security risk signal in {signal['geography_name']}",
                    "message": "; ".join(signal.get("reasons", [])),
                    "evidence": signal.get("components"),
                }
            )

    prices = marketpulse_service.prices(store, commodity_id=commodity_id)
    for change in prices.get("changes", []):
        value = change.get("change_pct_last_3_periods")
        if value is not None and abs(value) >= 10:
            items.append(
                {
                    "id": f"ALERT-PRICE-{change['market_id']}-{commodity_id}",
                    "severity": "warning" if abs(value) < 20 else "high",
                    "domain": "marketpulse",
                    "title": f"Price moved {value:+.1f}% at {change['market_id']}",
                    "message": "Three-period change in the latest market price.",
                    "evidence": change,
                }
            )

    forecasts = forecasting_service.latest_forecasts(store, commodity_id=commodity_id)
    if not forecasts.get("available"):
        items.append(
            {
                "id": "ALERT-NOFORECAST",
                "severity": "info",
                "domain": "forecasting",
                "title": "No completed forecast yet",
                "message": "Run a forecast job to populate forecast signals.",
                "evidence": {},
            }
        )

    items.sort(key=lambda item: SEVERITY_ORDER.get(item["severity"], 9))
    return {
        "alerts": items,
        "count": len(items),
        "counts_by_severity": {
            severity: sum(1 for item in items if item["severity"] == severity)
            for severity in ("high", "warning", "info")
        },
        "as_of": utc_now(),
    }


def _forecast_cards(forecasts: dict[str, Any]) -> list[dict[str, Any]]:
    cards = []
    for run in forecasts.get("runs", []):
        values = run.get("values", [])
        cards.append(
            {
                "forecast_run_id": run["id"],
                "domain": run.get("domain"),
                "target": run.get("target_name"),
                "target_code": run.get("target_indicator_code"),
                "commodity_name": run.get("commodity_name"),
                "geography_name": run.get("geography_name"),
                "model_family": run.get("model_family"),
                "model_version_id": run.get("model_version_id"),
                "horizon_months": run.get("horizon_months"),
                "data_cutoff": run.get("data_cutoff"),
                "unit_code": run.get("unit_code"),
                "first_period": values[0]["period"] if values else None,
                "first_value": values[0]["value"] if values else None,
                "last_period": values[-1]["period"] if values else None,
                "last_value": values[-1]["value"] if values else None,
                "interval_basis": run.get("interval_basis"),
                "limitations": run.get("limitations", []),
                "evaluation": {
                    "mae": (run.get("evaluation") or {}).get("metrics", {}).get("mae"),
                    "baseline_mae": (run.get("evaluation") or {})
                    .get("baseline_metrics", {})
                    .get("mae"),
                    "beats_baseline": (run.get("evaluation") or {}).get(
                        "beats_baseline"
                    ),
                },
            }
        )
    return cards


def overview(store, commodity_id: str = "MAIZE") -> dict[str, Any]:
    production = farmchain_service.production(store, commodity_id=commodity_id)
    production_trend = farmchain_service.national_production_trend(
        store, commodity_id=commodity_id
    )
    price_trend = marketpulse_service.national_price_trend(
        store, commodity_id=commodity_id
    )
    prices = marketpulse_service.prices(store, commodity_id=commodity_id)
    food = farmchain_service.food_security(store, commodity_id=commodity_id)
    balance = farmchain_service.surplus_deficit(store, commodity_id=commodity_id)
    opportunities = marketpulse_service.opportunities(store, commodity_id=commodity_id)
    chain = ere_service.impacts(store, commodity_id=commodity_id)
    forecasts = forecasting_service.latest_forecasts(store, commodity_id=commodity_id)
    freshness_data = freshness(store)
    alert_data = alerts(store, commodity_id=commodity_id)

    risk_signals = [
        signal
        for signal in food.get("signals", [])
        if signal.get("risk_level") in {"high", "medium"}
    ]
    risk_signals.sort(key=lambda signal: 0 if signal["risk_level"] == "high" else 1)

    map_points = []
    food_by_geo = {signal["geography_id"]: signal for signal in food.get("signals", [])}
    for row in balance.get("rows", []):
        geography = store.get("geographies", row.get("geography_id"))
        if not geography:
            continue
        risk = food_by_geo.get(row["geography_id"], {})
        map_points.append(
            {
                "geography_id": row["geography_id"],
                "geography_name": row.get("geography_name"),
                "latitude": geography.get("latitude"),
                "longitude": geography.get("longitude"),
                "balance_tonnes": row.get("balance_tonnes"),
                "balance_status": row.get("status"),
                "risk_level": risk.get("risk_level", "insufficient_data"),
            }
        )

    latest_production = (
        production_trend["points"][-1] if production_trend.get("points") else None
    )
    latest_price = price_trend["points"][-1] if price_trend.get("points") else None

    return {
        "domain": "dashboard",
        "commodity_id": commodity_id,
        "generated_at": utc_now(),
        "demo_disclaimer": "All figures are generated from synthetic demonstration data. Not official Zambian statistics.",
        "executive_indicators": [
            {
                "key": "national_production",
                "label": "Latest national crop output",
                "value": latest_production["value"] if latest_production else None,
                "unit": "TONNE",
                "period": latest_production["period"] if latest_production else None,
                "definition": "Sum of latest monthly actual production observations across districts.",
                "source": "FarmChain",
            },
            {
                "key": "average_market_price",
                "label": "Latest average market price",
                "value": latest_price["value"] if latest_price else None,
                "unit": "ZMW/kg",
                "period": latest_price["period"] if latest_price else None,
                "definition": "Mean of retail price observations across markets for the selected commodity.",
                "source": "MarketPulse",
            },
            {
                "key": "price_change_3p",
                "label": "Price change (3 periods)",
                "value": price_trend.get("change_pct"),
                "unit": "%",
                "period": latest_price["period"] if latest_price else None,
                "definition": "Percentage change between the first and last observation in the last three periods.",
                "source": "MarketPulse",
            },
            {
                "key": "high_risk_districts",
                "label": "Districts with high food-security risk signal",
                "value": sum(
                    1 for s in food.get("signals", []) if s.get("risk_level") == "high"
                ),
                "unit": "count",
                "period": None,
                "definition": "Count of districts meeting the component risk rules (not a composite index).",
                "source": "FarmChain",
            },
            {
                "key": "fresh_datasets",
                "label": "Datasets currently fresh",
                "value": freshness_data["summary"]["current"],
                "unit": f"of {freshness_data['summary']['total']}",
                "period": None,
                "definition": "Datasets whose latest observation is within twice the refresh cadence.",
                "source": "Governance",
            },
            {
                "key": "open_quality_issues",
                "label": "Open quality issues",
                "value": store.count("quality_issues", status="open"),
                "unit": "count",
                "period": None,
                "definition": "Validation warnings/errors recorded and not yet resolved.",
                "source": "Governance",
            },
        ],
        "data_freshness": freshness_data,
        "map": {
            "points": map_points,
            "resolution_note": "District points reflect source-supported district observations. No downscaling is applied.",
        },
        "trends": {
            "production": production_trend,
            "prices": price_trend,
        },
        "production": {
            "totals": production.get("totals"),
            "status_breakdown": production.get("status_breakdown"),
            "meta": production.get("meta"),
        },
        "food_security": {
            "signals": food.get("signals", []),
            "risk_districts": risk_signals,
            "composite_index_published": False,
            "methodology_note": food.get("methodology_note"),
        },
        "market": {
            "latest_prices": prices.get("latest", []),
            "comparability": prices.get("comparability"),
            "opportunities": opportunities.get("signals", []),
            "meta": prices.get("meta"),
        },
        "relationships": {
            "chain": chain.get("summary"),
            "narrative": chain.get("narrative"),
            "links": [
                {
                    "code": link.get("code"),
                    "name": link.get("name"),
                    "lag_months": link.get("lag_months"),
                    "evaluation_status": link.get("evaluation_status"),
                    "summary": link.get("summary"),
                }
                for link in chain.get("links", [])
            ],
            "causation_claim": False,
        },
        "forecasts": _forecast_cards(forecasts),
        "alerts": alert_data,
        "data_quality": {
            "open_quality_issues": store.count("quality_issues", status="open"),
            "ingestion_jobs": store.count("ingestion_jobs"),
            "failed_jobs": len(
                [
                    job
                    for job in store.all("ingestion_jobs")
                    if job.get("status") == "failed"
                ]
            ),
            "observations": store.count("observations"),
        },
    }


def reports(store, commodity_id: str = "MAIZE") -> dict[str, Any]:
    data = overview(store, commodity_id=commodity_id)
    return {
        "report_id": f"REPORT-OVERVIEW-{commodity_id}-{data['generated_at'][:10]}",
        "title": "ZEIN National Agriculture & Market Overview",
        "generated_at": data["generated_at"],
        "commodity_id": commodity_id,
        "sections": {
            "executive_indicators": data["executive_indicators"],
            "data_freshness": data["data_freshness"],
            "production": data["production"],
            "market": data["market"],
            "food_security": data["food_security"],
            "relationships": data["relationships"],
            "forecasts": data["forecasts"],
            "alerts": data["alerts"],
        },
        "caveats": [
            data["demo_disclaimer"],
            "Source dates, caveats and access restrictions must be preserved on export.",
            "Forecast intervals are derived from backtest residuals, not calibrated probabilities.",
        ],
    }
