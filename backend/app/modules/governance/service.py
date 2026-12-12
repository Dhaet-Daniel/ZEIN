"""Institutional data integration, validation, standardisation and lineage.

This is the Phase 1 foundation. Every downstream intelligence component reads
only *curated* observations produced here. The pipeline:

    raw upload -> preserved batch -> schema validation -> row validation
    -> quarantine/reject -> standardisation -> canonical observations
    -> provenance/lineage -> quality issues -> audit event

Nothing is silently coerced: invalid rows are quarantined with reason codes.
"""

from __future__ import annotations

import hashlib
import io
import math
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

import pandas as pd

from app.config import settings
from app.utils import (
    days_between,
    month_bounds,
    new_id,
    normalize_name,
    parse_iso_date,
    parse_month,
    sha256_bytes,
    utc_now,
)

# ---------------------------------------------------------------------------
# Schema definitions
# ---------------------------------------------------------------------------

SCHEMAS: dict[str, dict[str, Any]] = {
    "rainfall": {
        "label": "Rainfall / temperature",
        "required": ["district", "month", "rainfall_mm"],
        "optional": ["temperature_c", "source_note"],
        "natural_key": ["district", "month"],
    },
    "production": {
        "label": "Crop production",
        "required": ["district", "month", "crop", "production_tonnes"],
        "optional": ["area_ha", "season", "status_type"],
        "natural_key": ["district", "month", "crop"],
    },
    "market_prices": {
        "label": "Market prices",
        "required": ["market", "commodity", "date", "price_zmw", "unit", "currency"],
        "optional": ["price_type", "district"],
        "natural_key": ["market", "commodity", "date", "unit", "currency"],
    },
    "demand": {
        "label": "Consumer demand",
        "required": ["district", "month", "commodity", "demand_tonnes"],
        "optional": ["status_type"],
        "natural_key": ["district", "month", "commodity"],
    },
    "availability": {
        "label": "Market availability",
        "required": ["market", "district", "month", "commodity", "availability_tonnes"],
        "optional": [],
        "natural_key": ["market", "month", "commodity"],
    },
}

PRICE_UNIT_MAP = {
    "kg": "ZMW_KG",
    "kilogram": "ZMW_KG",
    "kilograms": "ZMW_KG",
}
ALLOWED_STATUS = {"actual", "projected", "estimated"}
ALLOWED_PRICE_CURRENCY = {"ZMW"}


class IngestionError(Exception):
    """Raised for dataset-level problems (not row-level)."""


# ---------------------------------------------------------------------------
# Small parsing helpers
# ---------------------------------------------------------------------------


def _blank(value: Any) -> bool:
    if value is None:
        return True
    text = str(value).strip()
    return text == "" or text.lower() in {"na", "n/a", "null", "none", "nan"}


def _num(value: Any) -> float | None:
    if _blank(value):
        return None
    text = str(value).strip().replace(",", "")
    try:
        number = float(text)
    except ValueError:
        return None
    if not math.isfinite(number):
        return None
    return number


def _issue(code: str, message: str, field: str | None = None) -> dict:
    return {"code": code, "message": message, "field": field}


def _season_for_month(month: str) -> str:
    year, mon = int(month[:4]), int(month[5:7])
    start = year if mon >= 10 else year - 1
    return f"{start}/{start + 1}"


# ---------------------------------------------------------------------------
# Reference resolution
# ---------------------------------------------------------------------------


def _reference_maps(store) -> dict[str, Any]:
    geographies = store.all("geographies")
    commodities = store.all("commodities")
    markets = store.all("markets")
    indicators = store.all("indicators")
    district_by_name = {
        normalize_name(g["name"]): g
        for g in geographies
        if g.get("level") == "district"
    }
    return {
        "geo_by_name": district_by_name,
        "geo_by_code": {g["code"]: g for g in geographies},
        "commodity_by_name": {normalize_name(c["name"]): c for c in commodities},
        "commodity_by_code": {c["code"].upper(): c for c in commodities},
        "market_by_name": {normalize_name(m["name"]): m for m in markets},
        "market_by_code": {m["code"].upper(): m for m in markets},
        "indicators": {i["code"]: i for i in indicators},
    }


def _resolve_geo(refs: dict, value: Any) -> dict | None:
    if _blank(value):
        return None
    return refs["geo_by_name"].get(normalize_name(value))


def _resolve_commodity(refs: dict, value: Any) -> dict | None:
    if _blank(value):
        return None
    key = normalize_name(value)
    if key in refs["commodity_by_name"]:
        return refs["commodity_by_name"][key]
    return refs["commodity_by_code"].get(str(value).strip().upper())


def _resolve_market(refs: dict, value: Any) -> dict | None:
    if _blank(value):
        return None
    key = normalize_name(value)
    if key in refs["market_by_name"]:
        return refs["market_by_name"][key]
    return refs["market_by_code"].get(str(value).strip().upper())


# ---------------------------------------------------------------------------
# Canonical observation builder
# ---------------------------------------------------------------------------


def _observation(
    ctx: dict,
    *,
    indicator_code: str,
    value: float,
    unit_code: str,
    status_type: str,
    observed_from: str,
    observed_to: str,
    observation_period: str,
    geography: dict | None = None,
    commodity: dict | None = None,
    market: dict | None = None,
    quality_status: str = "accepted",
    quality_score: float = 1.0,
    attributes: dict | None = None,
    transformations: list[str] | None = None,
    raw_row: dict | None = None,
) -> dict:
    indicator = ctx["refs"]["indicators"].get(indicator_code, {})
    return {
        "id": new_id("obs"),
        "indicator_code": indicator_code,
        "indicator_name": indicator.get("name", indicator_code),
        "domain": indicator.get("domain"),
        "geography_id": (geography or {}).get("code"),
        "geography_name": (geography or {}).get("name"),
        "province_code": (geography or {}).get("parent_code"),
        "commodity_id": (commodity or {}).get("code"),
        "commodity_name": (commodity or {}).get("name"),
        "market_id": (market or {}).get("code"),
        "market_name": (market or {}).get("name"),
        "observed_from": observed_from,
        "observed_to": observed_to,
        "observation_period": observation_period,
        "value": round(float(value), 6),
        "unit_code": unit_code,
        "status_type": status_type,
        "quality_status": quality_status,
        "quality_score": quality_score,
        "source_id": ctx["source"]["id"],
        "source_name": ctx["source"]["name"],
        "dataset_id": ctx["dataset"]["id"],
        "dataset_name": ctx["dataset"]["name"],
        "dataset_version_id": ctx["version_id"],
        "ingestion_job_id": ctx["job_id"],
        "access_classification": ctx["dataset"].get("classification", "internal"),
        "created_at": ctx["ingested_at"],
        "ingested_at": ctx["ingested_at"],
        "attributes": attributes or {},
        "lineage": {
            "original_filename": ctx["original_filename"],
            "content_hash": ctx["content_hash"],
            "source_row": raw_row or {},
            "transformations": transformations or [],
        },
    }


def _natural_key(obs: dict) -> str:
    # Dataset-scoped so two institutions reporting the same indicator/place/period
    # remain distinct observations rather than one silently suppressing the other.
    return "|".join(
        [
            obs.get("dataset_id") or "",
            obs["indicator_code"],
            obs.get("geography_id") or "",
            obs.get("commodity_id") or "",
            obs.get("market_id") or "",
            obs.get("observation_period") or "",
            obs.get("status_type") or "",
            obs.get("unit_code") or "",
        ]
    )


# ---------------------------------------------------------------------------
# Row handlers (one per schema type)
# ---------------------------------------------------------------------------


def _handle_rainfall(
    row: dict, refs: dict, ctx: dict
) -> tuple[list[dict], list[dict], list[dict]]:
    errors: list[dict] = []
    warnings: list[dict] = []
    observations: list[dict] = []

    district = _resolve_geo(refs, row.get("district"))
    if district is None:
        errors.append(
            _issue(
                "UNKNOWN_GEOGRAPHY",
                f"Unknown district '{row.get('district')}'",
                "district",
            )
        )
    month = parse_month(row.get("month"))
    if month is None:
        errors.append(
            _issue(
                "INVALID_PERIOD",
                f"Invalid month '{row.get('month')}' (expected YYYY-MM)",
                "month",
            )
        )
    rainfall = _num(row.get("rainfall_mm"))
    if _blank(row.get("rainfall_mm")):
        errors.append(_issue("MISSING_VALUE", "rainfall_mm is required", "rainfall_mm"))
    elif rainfall is None:
        errors.append(
            _issue("NON_NUMERIC", "rainfall_mm is not numeric", "rainfall_mm")
        )
    elif rainfall < 0:
        errors.append(
            _issue("NEGATIVE_VALUE", "rainfall_mm cannot be negative", "rainfall_mm")
        )
    elif rainfall > 4000:
        errors.append(
            _issue(
                "OUT_OF_RANGE",
                "rainfall_mm exceeds plausible range (0-4000 mm)",
                "rainfall_mm",
            )
        )
    elif rainfall > 1200:
        warnings.append(
            _issue(
                "OUTLIER",
                "rainfall_mm is unusually high; flagged for review",
                "rainfall_mm",
            )
        )

    if errors:
        return [], errors, warnings

    assert month is not None and rainfall is not None
    observed_from, observed_to = month_bounds(month)
    transformations = [
        f"mapped district '{row.get('district')}' -> {district['code']}",
        f"parsed month '{month}' -> observation period {month}",
        f"mapped rainfall_mm -> RAINFALL_MM (MM)",
    ]
    observations.append(
        _observation(
            ctx,
            indicator_code="RAINFALL_MM",
            value=rainfall,
            unit_code="MM",
            status_type="actual",
            observed_from=observed_from,
            observed_to=observed_to,
            observation_period=month,
            geography=district,
            transformations=transformations,
            raw_row=row,
        )
    )

    if not _blank(row.get("temperature_c")):
        temperature = _num(row.get("temperature_c"))
        if temperature is None:
            warnings.append(
                _issue(
                    "NON_NUMERIC_OPTIONAL",
                    "temperature_c is not numeric; temperature skipped",
                    "temperature_c",
                )
            )
        elif temperature < -5 or temperature > 55:
            warnings.append(
                _issue(
                    "OUT_OF_RANGE",
                    "temperature_c outside plausible range; temperature skipped",
                    "temperature_c",
                )
            )
        else:
            observations.append(
                _observation(
                    ctx,
                    indicator_code="TEMPERATURE_C",
                    value=temperature,
                    unit_code="C",
                    status_type="actual",
                    observed_from=observed_from,
                    observed_to=observed_to,
                    observation_period=month,
                    geography=district,
                    transformations=[f"mapped temperature_c -> TEMPERATURE_C (C)"],
                    raw_row=row,
                )
            )
    return observations, errors, warnings


def _handle_production(
    row: dict, refs: dict, ctx: dict
) -> tuple[list[dict], list[dict], list[dict]]:
    errors: list[dict] = []
    warnings: list[dict] = []
    observations: list[dict] = []

    district = _resolve_geo(refs, row.get("district"))
    if district is None:
        errors.append(
            _issue(
                "UNKNOWN_GEOGRAPHY",
                f"Unknown district '{row.get('district')}'",
                "district",
            )
        )
    commodity = _resolve_commodity(refs, row.get("crop"))
    if commodity is None:
        errors.append(
            _issue(
                "UNKNOWN_COMMODITY",
                f"Unknown crop/commodity '{row.get('crop')}'",
                "crop",
            )
        )
    month = parse_month(row.get("month"))
    if month is None:
        errors.append(
            _issue("INVALID_PERIOD", f"Invalid month '{row.get('month')}'", "month")
        )
    production = _num(row.get("production_tonnes"))
    if _blank(row.get("production_tonnes")):
        errors.append(
            _issue(
                "MISSING_VALUE", "production_tonnes is required", "production_tonnes"
            )
        )
    elif production is None:
        errors.append(
            _issue(
                "NON_NUMERIC", "production_tonnes is not numeric", "production_tonnes"
            )
        )
    elif production < 0:
        errors.append(
            _issue(
                "NEGATIVE_VALUE",
                "production_tonnes cannot be negative",
                "production_tonnes",
            )
        )

    status_type = str(row.get("status_type") or "actual").strip().lower()
    if status_type not in ALLOWED_STATUS:
        errors.append(
            _issue(
                "INVALID_STATUS",
                f"status_type '{status_type}' must be one of {sorted(ALLOWED_STATUS)}",
                "status_type",
            )
        )

    area = _num(row.get("area_ha"))
    if not _blank(row.get("area_ha")) and (area is None or area <= 0):
        warnings.append(
            _issue(
                "INVALID_AREA",
                "area_ha is not a positive number; yield not computed",
                "area_ha",
            )
        )

    if errors:
        return [], errors, warnings

    assert district and commodity and month and production is not None
    observed_from, observed_to = month_bounds(month)
    season = str(row.get("season") or "").strip() or _season_for_month(month)
    transformations = [
        f"mapped district '{row.get('district')}' -> {district['code']}",
        f"mapped crop '{row.get('crop')}' -> {commodity['code']}",
        f"parsed month '{month}' -> observation period {month}",
        f"applied status_type '{status_type}'",
        f"season resolved as '{season}'",
        "mapped production_tonnes -> PRODUCTION_TONNES (TONNE)",
    ]
    attributes = {"season": season}
    observations.append(
        _observation(
            ctx,
            indicator_code="PRODUCTION_TONNES",
            value=production,
            unit_code="TONNE",
            status_type=status_type,
            observed_from=observed_from,
            observed_to=observed_to,
            observation_period=month,
            geography=district,
            commodity=commodity,
            attributes=attributes,
            transformations=transformations,
            raw_row=row,
        )
    )
    if area is not None and area > 0:
        observations.append(
            _observation(
                ctx,
                indicator_code="AREA_HA",
                value=area,
                unit_code="HA",
                status_type=status_type,
                observed_from=observed_from,
                observed_to=observed_to,
                observation_period=month,
                geography=district,
                commodity=commodity,
                attributes=attributes,
                transformations=transformations + ["mapped area_ha -> AREA_HA (HA)"],
                raw_row=row,
            )
        )
        transformed = transformations + [
            "computed YIELD_T_HA = production_tonnes / area_ha"
        ]
        observations.append(
            _observation(
                ctx,
                indicator_code="YIELD_T_HA",
                value=production / area,
                unit_code="T_HA",
                status_type=status_type,
                observed_from=observed_from,
                observed_to=observed_to,
                observation_period=month,
                geography=district,
                commodity=commodity,
                attributes=attributes,
                transformations=transformed,
                raw_row=row,
            )
        )
    return observations, errors, warnings


def _handle_market_prices(
    row: dict, refs: dict, ctx: dict
) -> tuple[list[dict], list[dict], list[dict]]:
    errors: list[dict] = []
    warnings: list[dict] = []
    observations: list[dict] = []

    market = _resolve_market(refs, row.get("market"))
    if market is None:
        errors.append(
            _issue("UNKNOWN_MARKET", f"Unknown market '{row.get('market')}'", "market")
        )
    commodity = _resolve_commodity(refs, row.get("commodity"))
    if commodity is None:
        errors.append(
            _issue(
                "UNKNOWN_COMMODITY",
                f"Unknown commodity '{row.get('commodity')}'",
                "commodity",
            )
        )
    observed = parse_iso_date(row.get("date"))
    if observed is None:
        errors.append(
            _issue(
                "INVALID_DATE",
                f"Invalid date '{row.get('date')}' (expected YYYY-MM-DD)",
                "date",
            )
        )
    price = _num(row.get("price_zmw"))
    if _blank(row.get("price_zmw")):
        errors.append(_issue("MISSING_VALUE", "price_zmw is required", "price_zmw"))
    elif price is None:
        errors.append(_issue("NON_NUMERIC", "price_zmw is not numeric", "price_zmw"))
    elif price <= 0:
        errors.append(_issue("OUT_OF_RANGE", "price_zmw must be positive", "price_zmw"))

    unit_raw = normalize_name(row.get("unit", ""))
    unit_code = PRICE_UNIT_MAP.get(unit_raw)
    if unit_code is None:
        errors.append(
            _issue(
                "UNSUPPORTED_UNIT",
                f"Unsupported price unit '{row.get('unit')}'; no conversion applied",
                "unit",
            )
        )
    currency = str(row.get("currency") or "").strip().upper()
    if currency not in ALLOWED_PRICE_CURRENCY:
        errors.append(
            _issue(
                "UNSUPPORTED_CURRENCY",
                f"Currency '{currency}' not supported without an explicit exchange rate",
                "currency",
            )
        )

    district_value = row.get("district")
    if not _blank(district_value) and market is not None:
        district = _resolve_geo(refs, district_value)
        if district and market.get("geography_id") != district["code"]:
            warnings.append(
                _issue(
                    "GEOGRAPHY_MISMATCH",
                    "Row district differs from the market's registered district; using market geography",
                    "district",
                )
            )

    if errors:
        return [], errors, warnings

    assert market and commodity and observed and price is not None and unit_code
    geography = refs["geo_by_code"].get(market.get("geography_id"))
    period = observed.strftime("%Y-%m")
    transformations = [
        f"mapped market '{row.get('market')}' -> {market['code']}",
        f"mapped commodity '{row.get('commodity')}' -> {commodity['code']}",
        f"mapped unit '{row.get('unit')}' -> {unit_code}",
        f"validated currency '{currency}' (no conversion)",
        f"parsed date '{row.get('date')}' -> observation date",
        "mapped price_zmw -> MARKET_PRICE",
    ]
    observations.append(
        _observation(
            ctx,
            indicator_code="MARKET_PRICE",
            value=price,
            unit_code=unit_code,
            status_type="actual",
            observed_from=observed.isoformat(),
            observed_to=observed.isoformat(),
            observation_period=period,
            geography=geography,
            commodity=commodity,
            market=market,
            attributes={
                "price_type": str(row.get("price_type") or "retail"),
                "currency": currency,
            },
            transformations=transformations,
            raw_row=row,
        )
    )
    return observations, errors, warnings


def _handle_demand(
    row: dict, refs: dict, ctx: dict
) -> tuple[list[dict], list[dict], list[dict]]:
    errors: list[dict] = []
    warnings: list[dict] = []
    observations: list[dict] = []

    district = _resolve_geo(refs, row.get("district"))
    if district is None:
        errors.append(
            _issue(
                "UNKNOWN_GEOGRAPHY",
                f"Unknown district '{row.get('district')}'",
                "district",
            )
        )
    commodity = _resolve_commodity(refs, row.get("commodity"))
    if commodity is None:
        errors.append(
            _issue(
                "UNKNOWN_COMMODITY",
                f"Unknown commodity '{row.get('commodity')}'",
                "commodity",
            )
        )
    month = parse_month(row.get("month"))
    if month is None:
        errors.append(
            _issue("INVALID_PERIOD", f"Invalid month '{row.get('month')}'", "month")
        )
    demand = _num(row.get("demand_tonnes"))
    if _blank(row.get("demand_tonnes")):
        errors.append(
            _issue("MISSING_VALUE", "demand_tonnes is required", "demand_tonnes")
        )
    elif demand is None:
        errors.append(
            _issue("NON_NUMERIC", "demand_tonnes is not numeric", "demand_tonnes")
        )
    elif demand < 0:
        errors.append(
            _issue(
                "NEGATIVE_VALUE", "demand_tonnes cannot be negative", "demand_tonnes"
            )
        )

    status_type = str(row.get("status_type") or "estimated").strip().lower()
    if status_type not in ALLOWED_STATUS:
        errors.append(
            _issue(
                "INVALID_STATUS",
                f"status_type '{status_type}' is invalid",
                "status_type",
            )
        )

    if errors:
        return [], errors, warnings

    assert district and commodity and month and demand is not None
    observed_from, observed_to = month_bounds(month)
    observations.append(
        _observation(
            ctx,
            indicator_code="DEMAND_TONNES",
            value=demand,
            unit_code="TONNE",
            status_type=status_type,
            observed_from=observed_from,
            observed_to=observed_to,
            observation_period=month,
            geography=district,
            commodity=commodity,
            transformations=[
                f"mapped district '{row.get('district')}' -> {district['code']}",
                f"mapped commodity '{row.get('commodity')}' -> {commodity['code']}",
                f"applied status_type '{status_type}' (measurement/estimation state)",
                "mapped demand_tonnes -> DEMAND_TONNES (TONNE)",
            ],
            raw_row=row,
        )
    )
    return observations, errors, warnings


def _handle_availability(
    row: dict, refs: dict, ctx: dict
) -> tuple[list[dict], list[dict], list[dict]]:
    errors: list[dict] = []
    warnings: list[dict] = []
    observations: list[dict] = []

    market = _resolve_market(refs, row.get("market"))
    if market is None:
        errors.append(
            _issue("UNKNOWN_MARKET", f"Unknown market '{row.get('market')}'", "market")
        )
    commodity = _resolve_commodity(refs, row.get("commodity"))
    if commodity is None:
        errors.append(
            _issue(
                "UNKNOWN_COMMODITY",
                f"Unknown commodity '{row.get('commodity')}'",
                "commodity",
            )
        )
    district = _resolve_geo(refs, row.get("district"))
    if district is None:
        errors.append(
            _issue(
                "UNKNOWN_GEOGRAPHY",
                f"Unknown district '{row.get('district')}'",
                "district",
            )
        )
    month = parse_month(row.get("month"))
    if month is None:
        errors.append(
            _issue("INVALID_PERIOD", f"Invalid month '{row.get('month')}'", "month")
        )
    available = _num(row.get("availability_tonnes"))
    if _blank(row.get("availability_tonnes")):
        errors.append(
            _issue(
                "MISSING_VALUE",
                "availability_tonnes is required",
                "availability_tonnes",
            )
        )
    elif available is None:
        errors.append(
            _issue(
                "NON_NUMERIC",
                "availability_tonnes is not numeric",
                "availability_tonnes",
            )
        )
    elif available < 0:
        errors.append(
            _issue(
                "NEGATIVE_VALUE",
                "availability_tonnes cannot be negative",
                "availability_tonnes",
            )
        )

    if not errors and market is not None and district is not None:
        market_geo = refs["geo_by_code"].get(market.get("geography_id"))
        if market_geo and market_geo["code"] != district["code"]:
            warnings.append(
                _issue(
                    "GEOGRAPHY_MISMATCH",
                    "Row district differs from market geography; using market geography",
                    "district",
                )
            )

    if errors:
        return [], errors, warnings

    assert market and commodity and month and available is not None
    geography = refs["geo_by_code"].get(market.get("geography_id")) or district
    observed_from, observed_to = month_bounds(month)
    observations.append(
        _observation(
            ctx,
            indicator_code="AVAILABILITY_TONNES",
            value=available,
            unit_code="TONNE",
            status_type="actual",
            observed_from=observed_from,
            observed_to=observed_to,
            observation_period=month,
            geography=geography,
            commodity=commodity,
            market=market,
            transformations=[
                f"mapped market '{row.get('market')}' -> {market['code']}",
                f"mapped commodity '{row.get('commodity')}' -> {commodity['code']}",
                "mapped availability_tonnes -> AVAILABILITY_TONNES (TONNE)",
            ],
            raw_row=row,
        )
    )
    return observations, errors, warnings


HANDLERS: dict[str, Callable] = {
    "rainfall": _handle_rainfall,
    "production": _handle_production,
    "market_prices": _handle_market_prices,
    "demand": _handle_demand,
    "availability": _handle_availability,
}


# Serialises ingestion critical sections within a process (JSON store is in-process;
# Postgres additionally enforces uniqueness via constraints).
_INGESTION_LOCK = threading.RLock()


# ---------------------------------------------------------------------------
# Ingestion orchestration
# ---------------------------------------------------------------------------


def _read_csv(content: bytes) -> pd.DataFrame:
    last_error: Exception | None = None
    for encoding in ("utf-8-sig", "utf-8", "latin-1"):
        try:
            frame = pd.read_csv(
                io.BytesIO(content), dtype=str, keep_default_na=False, encoding=encoding
            )
            frame.columns = [
                str(column).strip().lower().replace(" ", "_")
                for column in frame.columns
            ]
            return frame
        except Exception as exc:  # noqa: BLE001 - try next encoding
            last_error = exc
    raise IngestionError(f"Could not parse CSV: {last_error}")


def _existing_natural_keys(store) -> set[str]:
    return {_natural_key(obs) for obs in store.all("observations")}


def ingest_csv(
    store,
    *,
    actor: str,
    dataset_id: str,
    filename: str,
    content: bytes,
) -> dict:
    dataset = store.get("datasets", dataset_id)
    if not dataset:
        raise IngestionError(f"Dataset '{dataset_id}' is not registered")
    schema = SCHEMAS.get(dataset.get("schema_type"))
    if not schema:
        raise IngestionError(
            f"Dataset '{dataset_id}' has unsupported schema_type '{dataset.get('schema_type')}'"
        )
    source = store.get("data_sources", dataset.get("source_id"))
    if not source:
        raise IngestionError(f"Dataset '{dataset_id}' references an unknown source")

    started_perf = time.perf_counter()
    now = utc_now()
    job_id = new_id("job")
    version_id = new_id("dver")
    content_hash = sha256_bytes(content)

    raw_path = settings.raw_dir / f"{job_id}_{Path(filename).name}"
    raw_path.write_bytes(content)

    job = {
        "id": job_id,
        "dataset_id": dataset_id,
        "dataset_name": dataset.get("name"),
        "source_id": source.get("id"),
        "source_name": source.get("name"),
        "method": "csv_upload",
        "original_filename": Path(filename).name,
        "raw_file_path": str(raw_path),
        "content_hash": content_hash,
        "size_bytes": len(content),
        "status": "processing",
        "rows_received": 0,
        "rows_accepted": 0,
        "rows_rejected": 0,
        "rows_duplicate": 0,
        "observations_accepted": 0,
        "warnings": 0,
        "errors": 0,
        "dataset_version_id": version_id,
        "created_by": actor,
        "started_at": now,
        "completed_at": None,
        "error_summary": None,
    }
    store.insert("ingestion_jobs", job)

    def fail(code: str, message: str) -> dict:
        store.insert(
            "quality_issues",
            {
                "id": new_id("qi"),
                "ingestion_job_id": job_id,
                "dataset_id": dataset_id,
                "dataset_version_id": version_id,
                "row_number": None,
                "severity": "error",
                "code": code,
                "message": message,
                "field": None,
                "status": "open",
                "raw_row": None,
                "created_at": utc_now(),
            },
        )
        store.update(
            "ingestion_jobs",
            job_id,
            {
                "status": "failed",
                "completed_at": utc_now(),
                "error_summary": message,
                "errors": 1,
            },
        )
        store.audit(
            actor,
            "ingestion.failed",
            "ingestion_job",
            job_id,
            "failure",
            {"code": code, "message": message},
        )
        return store.get("ingestion_jobs", job_id) or job

    try:
        frame = _read_csv(content)
    except IngestionError as exc:
        return fail("FILE_UNREADABLE", str(exc))
    after_read = time.perf_counter()

    if frame.empty:
        return fail("EMPTY_FILE", "The uploaded file contains no data rows")

    missing = [column for column in schema["required"] if column not in frame.columns]
    if missing:
        return fail(
            "MISSING_COLUMNS", f"Missing required columns: {', '.join(sorted(missing))}"
        )
    after_schema_validation = time.perf_counter()

    # dataset version is created only after schema-level validation passes
    version = {
        "id": version_id,
        "dataset_id": dataset_id,
        "version": f"v{store.count('dataset_versions', dataset_id=dataset_id) + 1}",
        "schema_type": dataset["schema_type"],
        "content_hash": content_hash,
        "ingestion_job_id": job_id,
        "created_at": now,
        "created_by": actor,
        "row_count": len(frame),
    }
    store.insert("dataset_versions", version)

    refs = _reference_maps(store)
    ctx = {
        "refs": refs,
        "source": source,
        "dataset": dataset,
        "version_id": version_id,
        "job_id": job_id,
        "ingested_at": now,
        "original_filename": Path(filename).name,
        "content_hash": content_hash,
    }
    handler = HANDLERS[dataset["schema_type"]]
    with _INGESTION_LOCK:
        seen_keys = _existing_natural_keys(store)

        accepted: list[dict] = []
        issues: list[dict] = []
        rows_received = rows_accepted = rows_rejected = rows_duplicate = 0
        observations_accepted = 0
        warning_count = 0
        validate_map_seconds = 0.0
        duplicate_detection_seconds = 0.0

        for row_number, (_, series) in enumerate(
            frame.iterrows(), start=2
        ):  # header is row 1
            rows_received += 1
            row = {
                str(key): ("" if value is None else str(value))
                for key, value in series.items()
            }
            stage_start = time.perf_counter()
            observations, errors, warnings = handler(row, refs, ctx)
            validate_map_seconds += time.perf_counter() - stage_start

            if errors:
                rows_rejected += 1
                issues.append(
                    {
                        "id": new_id("qi"),
                        "ingestion_job_id": job_id,
                        "dataset_id": dataset_id,
                        "dataset_version_id": version_id,
                        "row_number": row_number,
                        "severity": "error",
                        "code": errors[0]["code"],
                        "message": "; ".join(
                            f"{e['code']}: {e['message']}" for e in errors
                        ),
                        "field": errors[0].get("field"),
                        "status": "open",
                        "raw_row": row,
                        "created_at": utc_now(),
                    }
                )
                continue

            stage_start = time.perf_counter()
            new_observations = []
            for observation in observations:
                key = _natural_key(observation)
                if key in seen_keys:
                    continue
                seen_keys.add(key)
                new_observations.append(observation)
            duplicate_detection_seconds += time.perf_counter() - stage_start

            if not new_observations:
                rows_duplicate += 1
                continue

            if warnings:
                for warning in warnings:
                    warning_count += 1
                    issues.append(
                        {
                            "id": new_id("qi"),
                            "ingestion_job_id": job_id,
                            "dataset_id": dataset_id,
                            "dataset_version_id": version_id,
                            "row_number": row_number,
                            "severity": "warning",
                            "code": warning["code"],
                            "message": warning["message"],
                            "field": warning.get("field"),
                            "status": "open",
                            "raw_row": row,
                            "created_at": utc_now(),
                        }
                    )
                for observation in new_observations:
                    observation["quality_status"] = "warning"

            rows_accepted += 1
            observations_accepted += len(new_observations)
            accepted.extend(new_observations)

        after_map = time.perf_counter()
        try:
            if accepted:
                store.bulk_insert("observations", accepted)
            if issues:
                store.bulk_insert("quality_issues", issues)

            error_count = sum(1 for issue in issues if issue["severity"] == "error")
            if rows_rejected == 0:
                final_status = "completed"
            elif rows_accepted > 0 or rows_duplicate > 0:
                final_status = "completed_with_issues"
            else:
                final_status = "failed"

            completed_at = utc_now()
            store.update(
                "dataset_versions",
                version_id,
                {
                    "rows_accepted": rows_accepted,
                    "rows_rejected": rows_rejected,
                    "observations_accepted": observations_accepted,
                },
            )
            job = store.update(
                "ingestion_jobs",
                job_id,
                {
                    "status": final_status,
                    "rows_received": rows_received,
                    "rows_accepted": rows_accepted,
                    "rows_rejected": rows_rejected,
                    "rows_duplicate": rows_duplicate,
                    "observations_accepted": observations_accepted,
                    "warnings": warning_count,
                    "errors": error_count,
                    "completed_at": completed_at,
                    "error_summary": None
                    if error_count == 0
                    else f"{rows_rejected} row(s) quarantined",
                    "timings": {
                        "parse_seconds": round(after_read - started_perf, 4),
                        "schema_validation_seconds": round(
                            after_schema_validation - after_read, 4
                        ),
                        "validation_mapping_seconds": round(validate_map_seconds, 4),
                        "duplicate_detection_seconds": round(duplicate_detection_seconds, 4),
                        "persistence_seconds": round(time.perf_counter() - after_map, 4),
                        "total_seconds": round(time.perf_counter() - started_perf, 4),
                        # Backward-compatible aggregate kept for existing report readers.
                        "read_seconds": round(after_read - started_perf, 4),
                        "validate_map_seconds": round(after_map - after_read, 4),
                        "commit_seconds": round(time.perf_counter() - after_map, 4),
                    },
                },
            )
            store.update(
                "datasets",
                dataset_id,
                {
                    "last_ingested_at": completed_at,
                    "last_ingestion_job_id": job_id,
                    "status": "active",
                },
            )
            store.audit(
                actor,
                "ingestion.completed",
                "ingestion_job",
                job_id,
                "success",
                {
                    "dataset_id": dataset_id,
                    "rows_accepted": rows_accepted,
                    "rows_rejected": rows_rejected,
                    "rows_duplicate": rows_duplicate,
                    "observations_accepted": observations_accepted,
                    "status": final_status,
                },
            )
            return job or {}
        except Exception as exc:
            # Compensating rollback to avoid partial commits when persistence fails mid-way.
            try:
                store.delete_many("observations", [obs["id"] for obs in accepted])
                store.delete_many("quality_issues", [issue["id"] for issue in issues])
            except Exception:
                pass
            store.update(
                "ingestion_jobs",
                job_id,
                {
                    "status": "failed",
                    "rows_received": rows_received,
                    "rows_accepted": 0,
                    "rows_rejected": rows_rejected,
                    "rows_duplicate": rows_duplicate,
                    "observations_accepted": 0,
                    "warnings": warning_count,
                    "errors": sum(1 for issue in issues if issue["severity"] == "error") + 1,
                    "completed_at": utc_now(),
                    "error_summary": f"Persistence failed: {exc}",
                },
            )
            store.audit(
                actor,
                "ingestion.failed",
                "ingestion_job",
                job_id,
                "failure",
                {"dataset_id": dataset_id, "error": str(exc)},
            )
            raise


# ---------------------------------------------------------------------------
# Registration + freshness helpers
# ---------------------------------------------------------------------------


def register_source(store, actor: str, payload: dict) -> dict:
    record = {
        "id": payload.get("id") or new_id("src").upper(),
        "name": payload["name"],
        "provider": payload.get("provider") or payload["name"],
        "organization_code": payload.get("organization_code"),
        "source_type": payload.get("source_type", "institutional"),
        "contact": payload.get("contact"),
        "classification": payload.get("classification", "internal"),
        "notes": payload.get("notes"),
        "is_synthetic": payload.get("is_synthetic", False),
        "status": "active",
        "created_at": utc_now(),
        "created_by": actor,
    }
    store.insert("data_sources", record)
    store.audit(
        actor,
        "source.registered",
        "data_source",
        record["id"],
        "success",
        {"name": record["name"]},
    )
    return record


def register_dataset(store, actor: str, payload: dict) -> dict:
    if not store.get("data_sources", payload["source_id"]):
        raise IngestionError(f"Source '{payload['source_id']}' does not exist")
    if payload.get("schema_type") not in SCHEMAS:
        raise IngestionError(
            f"schema_type must be one of {sorted(SCHEMAS)} for standardisation to work"
        )
    record = {
        "id": payload.get("id") or new_id("dset").upper(),
        "name": payload["name"],
        "description": payload.get("description", ""),
        "source_id": payload["source_id"],
        "owner_organization": (
            store.get("data_sources", payload["source_id"]) or {}
        ).get("organization_code"),
        "domain": payload.get("domain", "farmchain"),
        "schema_type": payload["schema_type"],
        "indicator_codes": payload.get("indicator_codes", []),
        "classification": payload.get("classification", "internal"),
        "access_level": "restricted",
        "shared_with_orgs": [],
        "refresh_cadence": payload.get("refresh_cadence", "monthly"),
        "cadence_days": payload.get("cadence_days", 30),
        "status": "registered",
        "is_synthetic": payload.get("is_synthetic", False),
        "disclaimer": payload.get("disclaimer"),
        "created_at": utc_now(),
        "created_by": actor,
        "last_ingested_at": None,
        "last_ingestion_job_id": None,
    }
    store.insert("datasets", record)
    store.audit(
        actor,
        "dataset.registered",
        "dataset",
        record["id"],
        "success",
        {"name": record["name"]},
    )
    return record


def schema_catalogue() -> dict:
    return {
        key: {
            "label": value["label"],
            "required_columns": value["required"],
            "optional_columns": value["optional"],
        }
        for key, value in SCHEMAS.items()
    }


def dataset_freshness(store) -> list[dict]:
    now = utc_now()
    observations = store.all("observations")
    result = []
    for dataset in store.all("datasets"):
        dataset_obs = [o for o in observations if o.get("dataset_id") == dataset["id"]]
        latest = (
            max(dataset_obs, key=lambda o: o.get("observed_to") or "")
            if dataset_obs
            else None
        )
        latest_observation = latest.get("observed_to") if latest else None
        staleness = (
            days_between(latest_observation, now[:10]) if latest_observation else None
        )
        cadence = dataset.get("cadence_days", 30) or 30
        if not dataset_obs:
            status = "no_data"
        elif staleness is not None and staleness > cadence * 2:
            status = "stale"
        else:
            status = "current"
        result.append(
            {
                "dataset_id": dataset["id"],
                "dataset_name": dataset["name"],
                "domain": dataset.get("domain"),
                "source_id": dataset.get("source_id"),
                "source_name": (
                    store.get("data_sources", dataset.get("source_id")) or {}
                ).get("name"),
                "last_ingested_at": dataset.get("last_ingested_at"),
                "latest_observation_period": latest.get("observation_period")
                if latest
                else None,
                "latest_observation_to": latest_observation,
                "staleness_days": staleness,
                "cadence_days": cadence,
                "status": status,
                "refresh_cadence": dataset.get("refresh_cadence"),
                "is_synthetic": dataset.get("is_synthetic", False),
                "observation_count": len(dataset_obs),
            }
        )
    return result


def observations_with_lineage(store, observation_id: str) -> dict | None:
    return store.get("observations", observation_id)
