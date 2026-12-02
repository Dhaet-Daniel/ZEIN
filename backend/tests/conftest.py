"""Test configuration.

Sets up an isolated store directory and lets the app bootstrap the demo data
through the real ingestion pipeline before API tests run.
"""

from __future__ import annotations

import os
import shutil
import tempfile
from pathlib import Path

import pytest

_TEST_DATA_DIR = Path(tempfile.mkdtemp(prefix="zein_test_"))
os.environ["ZEIN_DATA_DIR"] = str(_TEST_DATA_DIR)
os.environ["ZEIN_AUTOLOAD_DEMO"] = "true"
os.environ["ZEIN_JWT_SECRET"] = "zein-test-secret-change-me-0123456789abcdef"

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as test_client:
        yield test_client
    shutil.rmtree(_TEST_DATA_DIR, ignore_errors=True)


def login(client: TestClient, email: str, password: str) -> dict[str, str]:
    response = client.post(
        "/api/v1/auth/login", json={"email": email, "password": password}
    )
    assert response.status_code == 200, response.text
    token = response.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture(scope="session")
def analyst_headers(client):
    return login(client, "analyst@zein.gov.zm", "Analyst123!")


@pytest.fixture(scope="session")
def admin_headers(client):
    return login(client, "admin@zein.gov.zm", "Admin123!")


@pytest.fixture(scope="session")
def model_headers(client):
    return login(client, "modeler@zein.gov.zm", "Model123!")


@pytest.fixture(scope="session")
def auditor_headers(client):
    return login(client, "auditor@zein.gov.zm", "Auditor123!")


@pytest.fixture(scope="session")
def decision_headers(client):
    return login(client, "decision@zein.gov.zm", "Decision123!")
