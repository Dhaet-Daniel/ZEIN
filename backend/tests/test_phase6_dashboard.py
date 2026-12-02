from __future__ import annotations


def test_overview_composes_all_components(client, decision_headers):
    response = client.get(
        "/api/v1/dashboard/overview",
        headers=decision_headers,
        params={"commodity_id": "MAIZE"},
    )
    assert response.status_code == 200
    payload = response.json()

    assert payload["demo_disclaimer"]
    keys = {indicator["key"] for indicator in payload["executive_indicators"]}
    assert {
        "national_production",
        "average_market_price",
        "high_risk_districts",
        "fresh_datasets",
        "open_quality_issues",
    }.issubset(keys)

    assert len(payload["map"]["points"]) >= 3
    assert all(point["latitude"] is not None for point in payload["map"]["points"])
    assert payload["trends"]["production"]["points"]
    assert payload["trends"]["prices"]["points"]

    assert payload["food_security"]["composite_index_published"] is False
    assert payload["relationships"]["causation_claim"] is False
    assert payload["relationships"]["chain"]["evaluated_links"] == 3
    assert payload["forecasts"]
    assert payload["alerts"]["alerts"]


def test_alerts_and_freshness(client, analyst_headers):
    alerts = client.get("/api/v1/dashboard/alerts", headers=analyst_headers)
    assert alerts.status_code == 200
    assert "counts_by_severity" in alerts.json()

    freshness = client.get("/api/v1/dashboard/freshness", headers=analyst_headers)
    assert freshness.status_code == 200
    summary = freshness.json()["summary"]
    assert summary["total"] >= 3
    assert (
        summary["current"] + summary["stale"] + summary["no_data"] == summary["total"]
    )


def test_report_preserves_caveats(client, analyst_headers):
    response = client.get("/api/v1/dashboard/reports", headers=analyst_headers)
    assert response.status_code == 200
    payload = response.json()
    assert payload["report_id"]
    assert payload["sections"]["executive_indicators"]
    assert any("synthetic" in caveat.lower() for caveat in payload["caveats"])
    assert any("forecast" in caveat.lower() for caveat in payload["caveats"])
