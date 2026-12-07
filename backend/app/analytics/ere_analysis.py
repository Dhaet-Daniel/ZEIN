"""Statistical association analysis for the Economic Relationship Engine.

The ERE is NOT a black-box relationship finder. Relationship definitions are
explicit and versioned. This module only computes lag-aligned statistical
association to *support expert-defined hypotheses*. It never claims causation.
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from app.analytics.common import observations_df
from app.utils import utc_now

COMMODITY_INDICATORS = {
    "PRODUCTION_TONNES",
    "AVAILABILITY_TONNES",
    "MARKET_PRICE",
    "DEMAND_TONNES",
    "AREA_HA",
    "YIELD_T_HA",
}
MEAN_INDICATORS = {"MARKET_PRICE", "RAINFALL_MM", "TEMPERATURE_C", "YIELD_T_HA"}

CAVEATS = [
    "Statistical association is not evidence of causation.",
    "Confounders such as inflation, irrigation, trade and policy are not controlled.",
    "Results are computed on synthetic demonstration data.",
]


def _aggregate_series(group: pd.DataFrame, indicator: str) -> pd.Series:
    aggregation = "mean" if indicator in MEAN_INDICATORS else "sum"
    series = group.groupby("observation_period")["value"].agg(aggregation).sort_index()
    if series.empty:
        return series
    start = pd.Period(str(series.index.min()), freq="M")
    end = pd.Period(str(series.index.max()), freq="M")
    index = pd.period_range(start, end, freq="M").astype(str)
    return series.reindex(index)


def _series_by_geography(frame: pd.DataFrame, indicator: str) -> dict[str, pd.Series]:
    result: dict[str, pd.Series] = {}
    if frame.empty:
        return result
    for geography_id, group in frame.groupby("geography_id", dropna=False):
        if not geography_id:
            continue
        result[geography_id] = _aggregate_series(group, indicator)
    return result


def _align(source: pd.Series, target: pd.Series, lag: int) -> pd.DataFrame:
    index = sorted(set(source.index) | set(target.index))
    aligned = pd.DataFrame(
        {
            "source": source.reindex(index),
            "target": target.reindex(index),
        },
        index=index,
    )
    if lag:
        aligned["source"] = aligned["source"].shift(lag)
    return aligned.dropna()


def _strength(value: float) -> str:
    magnitude = abs(value)
    if magnitude >= 0.7:
        return "strong"
    if magnitude >= 0.4:
        return "moderate"
    if magnitude >= 0.2:
        return "weak"
    return "negligible"


def _direction(value: float) -> str:
    return "positive" if value >= 0 else "negative"


def evaluate_relationship(store, relationship: dict) -> dict[str, Any]:
    source_indicator = relationship["source_indicator_code"]
    target_indicator = relationship["target_indicator_code"]

    if target_indicator == "FOOD_SECURITY_RISK":
        return {
            "relationship_id": relationship["id"],
            "code": relationship.get("code"),
            "name": relationship.get("name"),
            "evaluation_status": "not_evaluated",
            "reason": "No approved food-security risk series exists; the link remains a hypothesis (ADR-11).",
            "causation_claim": False,
            "summary": None,
            "groups": [],
            "caveats": CAVEATS,
            "generated_at": utc_now(),
        }

    commodity = (relationship.get("applicability") or {}).get("commodity")
    frame = observations_df(store)
    frame = frame[frame["status_type"] == "actual"]

    source_frame = frame[frame["indicator_code"] == source_indicator]
    target_frame = frame[frame["indicator_code"] == target_indicator]
    if source_indicator in COMMODITY_INDICATORS and commodity:
        source_frame = source_frame[source_frame["commodity_id"] == commodity]
    if target_indicator in COMMODITY_INDICATORS and commodity:
        target_frame = target_frame[target_frame["commodity_id"] == commodity]

    source_series = _series_by_geography(source_frame, source_indicator)
    target_series = _series_by_geography(target_frame, target_indicator)
    geography_names = (
        pd.concat([source_frame, target_frame])[["geography_id", "geography_name"]]
        .dropna()
        .drop_duplicates()
        .set_index("geography_id")["geography_name"]
        .to_dict()
    )

    lag = int(relationship.get("lag_months") or 0)
    groups = []
    pooled_source: list[float] = []
    pooled_target: list[float] = []
    weighted_r_sum = 0.0
    total_pairs = 0

    for geography_id in sorted(set(source_series) & set(target_series)):
        aligned = _align(source_series[geography_id], target_series[geography_id], lag)
        if len(aligned) < 4:
            continue
        source_values = aligned["source"].to_numpy(dtype=float)
        target_values = aligned["target"].to_numpy(dtype=float)
        if np.std(source_values) == 0 or np.std(target_values) == 0:
            continue
        correlation = float(np.corrcoef(source_values, target_values)[0, 1])
        n = int(len(aligned))
        weighted_r_sum += correlation * n
        total_pairs += n
        pooled_source.extend(
            ((source_values - source_values.mean()) / source_values.std()).tolist()
        )
        pooled_target.extend(
            ((target_values - target_values.mean()) / target_values.std()).tolist()
        )
        groups.append(
            {
                "geography_id": geography_id,
                "geography_name": geography_names.get(geography_id, geography_id),
                "n": n,
                "correlation": round(correlation, 4),
                "strength": _strength(correlation),
                "direction_observed": _direction(correlation),
                "sample_periods": [aligned.index[0], aligned.index[-1]],
            }
        )

    claimed = relationship.get("direction")
    if not groups:
        return {
            "relationship_id": relationship["id"],
            "code": relationship.get("code"),
            "name": relationship.get("name"),
            "evaluation_status": "insufficient_data",
            "reason": "Not enough aligned observations to compute an association.",
            "causation_claim": False,
            "summary": None,
            "groups": [],
            "caveats": CAVEATS,
            "generated_at": utc_now(),
        }

    weighted_r = weighted_r_sum / total_pairs if total_pairs else 0.0
    pooled_r = (
        float(np.corrcoef(pooled_source, pooled_target)[0, 1])
        if len(pooled_source) > 1
        and np.std(pooled_source) > 0
        and np.std(pooled_target) > 0
        else None
    )
    observed_direction = _direction(weighted_r)
    if claimed in {"positive", "negative"}:
        consistent = observed_direction == claimed
    else:
        consistent = None

    return {
        "relationship_id": relationship["id"],
        "code": relationship.get("code"),
        "name": relationship.get("name"),
        "relationship_type": relationship.get("relationship_type"),
        "source_indicator_code": source_indicator,
        "target_indicator_code": target_indicator,
        "commodity_id": commodity,
        "lag_months": lag,
        "claimed_direction": claimed,
        "validation_state": relationship.get("validation_state"),
        "evaluation_status": "evaluated",
        "method": "Pearson correlation on lag-aligned monthly series, computed per district and pooled after z-scoring.",
        "groups": groups,
        "summary": {
            "n_geographies": len(groups),
            "n_pairs": total_pairs,
            "weighted_correlation": round(weighted_r, 4),
            "pooled_correlation": round(pooled_r, 4) if pooled_r is not None else None,
            "strength": _strength(weighted_r),
            "direction_observed": observed_direction,
            "direction_consistent_with_hypothesis": consistent,
            "association_label": "statistical association only",
        },
        "causation_claim": False,
        "caveats": CAVEATS,
        "confidence_language": "No confidence percentage is reported; correlation strength is descriptive, not probabilistic.",
        "generated_at": utc_now(),
    }


def evaluate_chain(
    store, commodity_id: str = "MAIZE", *, scope_key: str | None = None
) -> dict[str, Any]:
    definitions = {rel["id"]: rel for rel in store.all("relationship_definitions")}
    chain_ids = ["REL-FC-01", "REL-FC-02", "REL-MP-01"]
    links = []
    for relationship_id in chain_ids:
        relationship = definitions.get(relationship_id)
        if relationship:
            links.append(evaluate_relationship(store, relationship))

    evaluated = [link for link in links if link.get("evaluation_status") == "evaluated"]
    correlations = [
        abs(link["summary"]["weighted_correlation"])
        for link in evaluated
        if link.get("summary")
    ]
    chain_strength = float(np.prod(correlations)) if correlations else 0.0
    consistent = all(
        link["summary"]["direction_consistent_with_hypothesis"]
        for link in evaluated
        if link.get("summary")
        and link["summary"]["direction_consistent_with_hypothesis"] is not None
    )

    narrative_parts = []
    for link in evaluated:
        summary = link["summary"]
        narrative_parts.append(
            f"{link['name']} (lag {link['lag_months']}m): r={summary['weighted_correlation']:+.2f} "
            f"across {summary['n_geographies']} districts."
        )

    return {
        "chain_id": "CHAIN-RAIN-PROD-AVAIL-PRICE-"
        + f"{commodity_id}-{scope_key or 'no-scope'}",
        "commodity_id": commodity_id,
        "links": links,
        "hypothesis_links_not_evaluated": [
            rel
            for rel in store.all("relationship_definitions")
            if rel["id"] not in chain_ids
        ],
        "summary": {
            "chain": "rainfall -> production -> availability -> price",
            "chain_strength_index": round(chain_strength, 4),
            "index_meaning": "Product of |correlation| across evaluated links. A descriptive association index, not a probability or causal effect.",
            "all_directions_consistent_with_hypothesis": consistent,
            "evaluated_links": len(evaluated),
        },
        "narrative": " ".join(narrative_parts),
        "causation_claim": False,
        "caveats": CAVEATS
        + [
            "Chain index multiplies descriptive associations and must not be read as a causal multiplier."
        ],
        "generated_at": utc_now(),
    }
