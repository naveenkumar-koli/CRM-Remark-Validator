from fastapi.testclient import TestClient

from app.main import app


def test_home_and_health() -> None:
    with TestClient(app) as client:
        home = client.get("/")
        assert home.status_code == 200
        assert "CRM Remark Validator" in home.text

        health = client.get("/api/v1/health")
        assert health.status_code == 200
        payload = health.json()
        assert payload["status"] == "ok"
        assert "model_ready" in payload


def test_rule_engine_short_circuits_model_for_symbols() -> None:
    with TestClient(app) as client:
        response = client.post(
            "/api/v1/validate",
            json={"remark": "----", "generate_suggestions": False},
        )
        assert response.status_code == 200
        payload = response.json()
        assert payload["classification"] == "INVALID"
        assert payload["classified_by"] == "rule_engine"
        assert payload["rule_engine"]["matched"] is True
