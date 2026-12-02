"""Shared DataFrame helpers for the intelligence services.

Domain services read curated observations only; they never read raw uploads.
This keeps provenance intact and makes the dashboard a pure presentation layer.
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from app.utils import days_between, utc_now

OBSERVATION_COLUMNS = [
    "id",
    "indicator_code",
    "indicator_name",
    "domain",
    "geography_id",
    "geography_name",
    "province_code",
    "commodity_id",
    "commodity_name",
    "market_id",
    "market_name",
    "observation_period",
    "observed_from",
    "observed_to",
    "value",
    "unit_code",
    "status_type",
    "quality_status",
    "source_id",
    "source_name",
    "dataset_id",
    "dataset_name",
    "ingestion_job_id",
    "created_at",
    "ingested_at",
    "attributes",
    "lineage",
]


def observations_df(store) -> pd.DataFrame:
    records = store.all("observations")
    if not records:
        frame = pd.DataFrame(columns=OBSERVATION_COLUMNS)
        frame["period_ts"] = pd.to_datetime(pd.Series(dtype="object"))
        return frame
    frame = pd.DataFrame(records)
    for column in OBSERVATION_COLUMNS:
        if column not in frame.columns:
            frame[column] = None
    frame["value"] = pd.to_numeric(frame["value"], errors="coerce")
    frame = frame[frame["value"].notna()].copy()
    frame["period_ts"] = pd.to_datetime(
        frame["observation_period"].astype(str) + "-01", errors="coerce"
    )
    frame["observed_from_ts"] = pd.to_datetime(frame["observed_from"], errors="coerce")
    frame["observed_to_ts"] = pd.to_datetime(frame["observed_to"], errors="coerce")
    return frame


def apply_filters(
    frame: pd.DataFrame,
    *,
    indicators: list[str] | None = None,
    geography_id: str | None = None,
    province_code: str | None = None,
    commodity_id: str | None = None,
    market_id: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
    status_types: list[str] | None = None,
) -> pd.DataFrame:
    result = frame
    if result.empty:
        return result
    if indicators:
        result = result[result["indicator_code"].isin(indicators)]
    if geography_id:
        result = result[result["geography_id"] == geography_id]
    if province_code:
        result = result[result["province_code"] == province_code]
    if commodity_id:
        result = result[result["commodity_id"] == commodity_id]
    if market_id:
        result = result[result["market_id"] == market_id]
    if date_from:
        result = result[result["observation_period"] >= date_from[:7]]
    if date_to:
        result = result[result["observation_period"] <= date_to[:7]]
    if status_types:
        result = result[result["status_type"].isin(status_types)]
    return result.copy()


def frame_meta(frame: pd.DataFrame) -> dict[str, Any]:
    if frame.empty:
        return {
            "available": False,
            "observation_count": 0,
            "sources": [],
            "latest_observation_period": None,
            "latest_ingested_at": None,
            "staleness_days": None,
            "quality_status_counts": {},
            "status_type_counts": {},
        }
    latest_to = frame["observed_to"].dropna().max() if "observed_to" in frame else None
    return {
        "available": True,
        "observation_count": int(len(frame)),
        "sources": sorted(frame["source_name"].dropna().unique().tolist()),
        "datasets": sorted(frame["dataset_name"].dropna().unique().tolist()),
        "latest_observation_period": frame["observation_period"].dropna().max(),
        "latest_ingested_at": frame["ingested_at"].dropna().max(),
        "staleness_days": days_between(str(latest_to), utc_now()[:10])
        if latest_to
        else None,
        "quality_status_counts": frame["quality_status"].value_counts().to_dict(),
        "status_type_counts": frame["status_type"].value_counts().to_dict(),
    }


def latest_per_group(frame: pd.DataFrame, keys: list[str]) -> pd.DataFrame:
    if frame.empty:
        return frame
    ordered = frame.dropna(subset=["period_ts"]).sort_values("period_ts")
    if ordered.empty:
        return ordered
    indexes = ordered.groupby(keys, dropna=False)["period_ts"].idxmax()
    return ordered.loc[indexes]


def to_records(frame: pd.DataFrame) -> list[dict[str, Any]]:
    if frame.empty:
        return []
    clean = frame.copy()
    for column in clean.columns:
        if pd.api.types.is_datetime64_any_dtype(clean[column]):
            clean[column] = clean[column].dt.strftime("%Y-%m-%d")
    clean = clean.where(pd.notnull(clean), None)
    records = clean.to_dict(orient="records")
    for record in records:
        for key, value in list(record.items()):
            if isinstance(value, (np.integer,)):
                record[key] = int(value)
            elif isinstance(value, (np.floating,)):
                record[key] = float(value)
            elif isinstance(value, (np.bool_,)):
                record[key] = bool(value)
    return records


def series_records(frame: pd.DataFrame) -> list[dict[str, Any]]:
    columns = [
        "indicator_code",
        "indicator_name",
        "observation_period",
        "observed_from",
        "observed_to",
        "geography_id",
        "geography_name",
        "province_code",
        "commodity_id",
        "commodity_name",
        "market_id",
        "market_name",
        "value",
        "unit_code",
        "status_type",
        "quality_status",
        "source_name",
        "dataset_name",
        "ingestion_job_id",
        "observed_to",
    ]
    present = [column for column in dict.fromkeys(columns) if column in frame.columns]
    ordered = frame.sort_values(["period_ts"])[present] if not frame.empty else frame
    return to_records(ordered)
