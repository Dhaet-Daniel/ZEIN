from __future__ import annotations


def test_production_keeps_actual_projected_distinct(client, analyst_headers):
    response = client.get(
        "/api/v1/farmchain/production",
        headers=analyst_headers,
        params={"commodity_id": "MAIZE"},
    )
    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["available"] is True
    assert payload["series"]
    statuses = {row["status_type"] for row in payload["series"]}
    assert "actual" in statuses
    assert "projected" in statuses
    indicators = {row["indicator_code"] for row in payload["series"]}
    assert {"PRODUCTION_TONNES", "AREA_HA", "YIELD_T_HA"}.issubset(indicators)
    assert payload["meta"]["sources"]


def test_weather_and_storage_states(client, analyst_headers):
    weather = client.get("/api/v1/farmchain/weather", headers=analyst_headers)
    assert weather.status_code == 200
    indicators = {row["indicator_code"] for row in weather.json()["series"]}
    assert {"RAINFALL_MM", "TEMPERATURE_C"}.issubset(indicators)

    storage = client.get("/api/v1/farmchain/storage", headers=analyst_headers)
    assert storage.status_code == 200
    assert storage.json()["available"] is False
    assert "storage" in storage.json()["message"].lower()


def test_food_security_components_not_composite(client, analyst_headers):
    response = client.get(
        "/api/v1/farmchain/food-security",
        headers=analyst_headers,
        params={"commodity_id": "MAIZE"},
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["composite_index_published"] is False
    levels = {signal["risk_level"] for signal in payload["signals"]}
    assert "high" in levels
    assert "low" in levels or "medium" in levels
    high = next(
        signal for signal in payload["signals"] if signal["risk_level"] == "high"
    )
    assert high["components"]["supply_coverage_ratio"] is not None


def test_surplus_deficit_and_recommendations(client, analyst_headers):
    balance = client.get(
        "/api/v1/farmchain/surplus-deficit",
        headers=analyst_headers,
        params={"commodity_id": "MAIZE"},
    )
    assert balance.status_code == 200
    rows = balance.json()["rows"]
    statuses = {row["status"] for row in rows}
    assert "deficit" in statuses
    assert "surplus" in statuses
    deficit = next(row for row in rows if row["status"] == "deficit")
    assert "rolling_12_month" in deficit["formula"]
    assert deficit["inputs"]["production"]["source"]

    recommendations = client.get(
        "/api/v1/farmchain/recommendations",
        headers=analyst_headers,
        params={"commodity_id": "MAIZE"},
    )
    assert recommendations.status_code == 200
    payload = recommendations.json()
    assert payload["options"]
    option = payload["options"][0]
    assert option["human_review_required"] is True
    assert option["constraints_missing"]
    assert (
        sum(allocation["quantity_tonnes"] for allocation in option["proposed_options"])
        > 0
    )


def test_farmchain_forecast_reference(client, analyst_headers):
    response = client.get("/api/v1/farmchain/forecasts", headers=analyst_headers)
    assert response.status_code == 200
    assert response.json()["available"] is True
