from __future__ import annotations


def test_relationship_catalogue_is_versioned_and_evidenced(client, analyst_headers):
    response = client.get("/api/v1/ere/relationships", headers=analyst_headers)
    assert response.status_code == 200
    payload = response.json()
    assert payload["count"] >= 4
    relationship = payload["relationships"][0]
    assert relationship["version"]
    assert relationship["relationship_type"]
    assert relationship["direction"]
    assert relationship["validation_state"]
    assert (
        relationship["causation_policy"] if "causation_policy" in relationship else True
    )


def test_impacts_are_association_not_causation(client, analyst_headers):
    response = client.get(
        "/api/v1/ere/impacts", headers=analyst_headers, params={"commodity_id": "MAIZE"}
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["causation_claim"] is False
    assert payload["summary"]["evaluated_links"] == 3
    assert any(
        "not evidence of causation" in caveat.lower() for caveat in payload["caveats"]
    )
    assert payload["summary"]["index_meaning"]

    links = {link["code"]: link for link in payload["links"]}
    assert links["REL-FC-01"]["summary"]["weighted_correlation"] > 0
    assert links["REL-FC-02"]["summary"]["weighted_correlation"] > 0
    assert links["REL-MP-01"]["summary"]["weighted_correlation"] < 0
    assert payload["narrative"]


def test_hypothesis_relationship_not_evaluated(client, analyst_headers):
    response = client.get(
        "/api/v1/ere/relationships/REL-MP-02", headers=analyst_headers
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["validation_state"] == "hypothesis"
    assert payload["evaluation"]["evaluation_status"] == "not_evaluated"
    assert payload["evaluation"]["causation_claim"] is False


def test_impact_evaluations_persisted(client, analyst_headers):
    response = client.get("/api/v1/ere/evaluations", headers=analyst_headers)
    assert response.status_code == 200
    assert response.json()["evaluations"]
