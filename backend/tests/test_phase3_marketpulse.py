from __future__ import annotations


def test_prices_preserve_units_and_comparability(client, analyst_headers):
    response = client.get(
        "/api/v1/marketpulse/prices",
        headers=analyst_headers,
        params={"commodity_id": "MAIZE"},
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["available"] is True
    assert payload["comparability"]["comparable"] is True
    assert payload["comparability"]["units_found"] == ["ZMW_KG"]
    latest = payload["latest"][0]
    assert latest["currency"] == "ZMW"
    assert latest["market_name"]
    assert latest["observation_period"]


def test_explicit_comparison(client, analyst_headers):
    response = client.get(
        "/api/v1/marketpulse/comparison",
        headers=analyst_headers,
        params=[
            ("commodity_id", "MAIZE"),
            ("market_id", "MKT-LUSAKA-CITY"),
            ("market_id", "MKT-KITWE"),
        ],
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["comparability"]["comparable"] is True
    assert len(payload["rows"]) >= 2


def test_availability_and_demand(client, analyst_headers):
    availability = client.get(
        "/api/v1/marketpulse/availability",
        headers=analyst_headers,
        params={"commodity_id": "MAIZE"},
    )
    assert availability.status_code == 200
    assert availability.json()["available"] is True

    demand = client.get(
        "/api/v1/marketpulse/demand",
        headers=analyst_headers,
        params={"commodity_id": "MAIZE"},
    )
    assert demand.status_code == 200
    assert demand.json()["available"] is True
    assert demand.json()["measurement_note"]


def test_market_gap_signals_expose_inputs(client, analyst_headers):
    response = client.get(
        "/api/v1/marketpulse/opportunities",
        headers=analyst_headers,
        params={"commodity_id": "MAIZE"},
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["signals"]
    signal = payload["signals"][0]
    assert "rule_basis" in payload
    assert "profitability" in signal["limitations"].lower()
    assert signal["inputs"]["demand"]["source"]


def test_marketpulse_forecast_reference(client, analyst_headers):
    response = client.get("/api/v1/marketpulse/forecasts", headers=analyst_headers)
    assert response.status_code == 200
    assert response.json()["available"] is True
