"""Economic Relationship Engine service: catalogue, evaluation, impact chains."""

from __future__ import annotations

from typing import Any

from app.analytics.ere_analysis import evaluate_chain, evaluate_relationship
from app.demo import scoped_output_metadata
from app.utils import utc_now


def _attach_evidence(store, relationship: dict) -> dict:
    result = dict(relationship)
    evidence = []
    for evidence_id in relationship.get("evidence_ids", []):
        record = store.get("relationship_evidence", evidence_id)
        if record:
            evidence.append(record)
    result["evidence"] = evidence
    return result


def list_relationships(store) -> dict[str, Any]:
    relationships = [
        _attach_evidence(store, rel) for rel in store.all("relationship_definitions")
    ]
    return {
        "relationships": relationships,
        "count": len(relationships),
        "causation_policy": "Statistical correlation is never presented as proven causation.",
    }


def get_relationship(store, relationship_id: str) -> dict[str, Any] | None:
    relationship = store.get("relationship_definitions", relationship_id)
    if not relationship:
        matches = store.find("relationship_definitions", code=relationship_id)
        relationship = matches[0] if matches else None
    if not relationship:
        return None
    enriched = _attach_evidence(store, relationship)
    enriched["evaluation"] = evaluate_relationship(store, relationship)
    return enriched


def relationships_by_code(store) -> dict[str, dict]:
    return {rel["code"]: rel for rel in store.all("relationship_definitions")}


def impacts(store, commodity_id: str = "MAIZE") -> dict[str, Any]:
    scope_metadata = scoped_output_metadata(store)
    chain = evaluate_chain(
        store, commodity_id=commodity_id, scope_key=scope_metadata["scope_key"]
    )
    record = {
        "id": chain["chain_id"],
        "commodity_id": commodity_id,
        "generated_at": chain["generated_at"],
        "summary": chain["summary"],
        "links": [
            {
                "code": link.get("code"),
                "name": link.get("name"),
                "evaluation_status": link.get("evaluation_status"),
                "summary": link.get("summary"),
            }
            for link in chain["links"]
        ],
        "causation_claim": False,
        "narrative": chain["narrative"],
        **scope_metadata,
    }
    store.upsert("impact_evaluations", record)
    return chain


def recent_impacts(store) -> dict[str, Any]:
    return {
        "evaluations": store.all("impact_evaluations"),
        "generated_at": utc_now(),
    }
