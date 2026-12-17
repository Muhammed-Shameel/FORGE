from __future__ import annotations

from fastapi.testclient import TestClient


def test_health_endpoint_unconfigured(client: TestClient) -> None:
    response = client.get("/api/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["database_ok"] is True
    assert data["gemini_configured"] is False
    assert data["gemini_model"] == "gemini-test-model"
    assert "gemini_api_key" not in data


def test_settings_endpoint_never_exposes_api_key(client: TestClient) -> None:
    response = client.get("/api/settings")
    assert response.status_code == 200
    data = response.json()
    assert data["gemini_configured"] is False
    assert data["gemini_model"] == "gemini-test-model"
    assert data["prompt_version"]
    assert "gemini_api_key" not in data


def test_connection_test_fails_cleanly_without_key(client: TestClient) -> None:
    response = client.post("/api/settings/test-connection")
    assert response.status_code == 200
    data = response.json()
    assert data["ok"] is False
    assert "GEMINI_API_KEY" in data["message"]
