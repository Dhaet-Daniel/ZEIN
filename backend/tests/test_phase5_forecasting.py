from __future__ import annotations


def test_model_catalogue(client, analyst_headers):
    response = client.get("/api/v1/forecast/models", headers=analyst_headers)
    assert response.status_code == 200
    payload = response.json()
    assert len(payload["definitions"]) == 2
    for definition in payload["definitions"]:
        assert len(definition["versions"]) == 3


def test_forecast_runs_are_versioned_and_evaluated(client, analyst_headers):
    response = client.get("/api/v1/forecasts", headers=analyst_headers)
    assert response.status_code == 200
    runs = response.json()["runs"]
    assert len(runs) >= 2

    production = next(
        run for run in runs if run["target_indicator_code"] == "PRODUCTION_TONNES"
    )
    detail = client.get(
        f"/api/v1/forecasts/{production['id']}", headers=analyst_headers
    )
    assert detail.status_code == 200
    run = detail.json()
    assert run["status"] == "completed"
    assert run["model_version_id"]
    assert run["data_cutoff"]
    assert run["input_series_hash"]
    assert run["input_series"]
    assert len(run["values"]) == run["horizon_months"]
    assert run["values"][0]["period"] > run["input_series"][-1]["period"]
    assert run["evaluation"]["metrics"]["mae"] >= 0
    assert "baseline_metrics" in run["evaluation"]
    assert run["interval_basis"]

    evaluation = client.get(
        f"/api/v1/forecasts/{production['id']}/evaluation", headers=analyst_headers
    )
    assert evaluation.status_code == 200
    assert evaluation.json()["evaluation"]["test_periods"]


def test_model_analyst_can_run_forecast(client, model_headers):
    response = client.post(
        "/api/v1/forecast-jobs",
        headers=model_headers,
        json={
            "target_code": "PRODUCTION_TONNES",
            "commodity_id": "MAIZE",
            "horizon_months": 3,
        },
    )
    assert response.status_code == 201, response.text
    payload = response.json()
    assert payload["status"] == "completed"
    run = payload["run"]
    assert len(run["values"]) == 3
    assert run["selection_reason"]


def test_invalid_target_rejected(client, model_headers):
    response = client.post(
        "/api/v1/forecast-jobs",
        headers=model_headers,
        json={"target_code": "NOT_A_TARGET", "commodity_id": "MAIZE"},
    )
    assert response.status_code == 400
