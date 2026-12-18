import json
import csv
import io

from fastapi.testclient import TestClient

from app.main import app
from app.models.schemas import SuggestionSource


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


def test_single_stream_keeps_the_existing_json_result_contract():
    body = {"remark": "good", "generate_suggestions": True}
    with TestClient(app) as client:
        legacy = client.post("/api/v1/validate", json=body)
        response = client.post("/api/v1/validate", json=body, headers={"Accept": "application/x-ndjson"})
    assert response.headers["content-type"].startswith("application/x-ndjson")
    assert response.headers["x-accel-buffering"] == "no"
    events = [json.loads(line) for line in response.text.splitlines()]
    assert [e["event"] for e in events] == ["classification", "result", "complete"]
    first, final, _ = events
    assert first["result"]["request_id"] == final["result"]["request_id"]
    assert first["result"]["suggestions"] == []
    assert final["result"]["classification"] == legacy.json()["classification"] == "INVALID"
    assert final["result"]["suggestions"] == legacy.json()["suggestions"] == ["Positive assessment.", "Favorable impression."]
    assert set(final["result"]) == set(legacy.json())


def test_batch_stream_only_exposes_final_rewrites(monkeypatch):
    def generate(remark, *_args, **_kwargs):
        first = f"First approved wording for {remark}."
        return [first, f"Alternate wording for {remark}."], SuggestionSource.LOCAL_LLM

    with TestClient(app) as client:
        monkeypatch.setattr(app.state.suggestion_service, "generate", generate)
        response = client.post(
            "/api/v1/validate/batch",
            json={"remarks": ["good", "bad"], "generate_suggestions": True},
            headers={"Accept": "application/x-ndjson", "X-Request-ID": "batch-progress"},
        )
    events = [json.loads(line) for line in response.text.splitlines()]
    assert [e["event"] for e in events] == [
        "classification", "classification", "result", "result", "complete",
    ]
    assert [e["index"] for e in events[:-1]] == [0, 1, 0, 1]
    assert [e["result"]["request_id"] for e in events[:2]] == ["batch-progress-1", "batch-progress-2"]
    assert [e["result"]["suggestions"] for e in events[:2]] == [[], []]
    for event, remark in zip(events[2:4], ["good", "bad"], strict=True):
        assert event["result"]["remark"] == remark
        assert event["result"]["suggestions"] == [f"First approved wording for {remark}.", f"Alternate wording for {remark}."]
    assert events[-1]["count"] == 2


def test_file_validation_includes_consolidated_rewrites_and_notices():
    source = io.StringIO()
    csv.writer(source).writerows([
        ["Remark"],
        ["A: Invoice sent.\nB: Budget rejected.\nC: xyz !!!"],
        ["ग्राहक ने प्रस्ताव अस्वीकार कर दिया है।"],
    ])
    with TestClient(app) as client:
        response = client.post(
            "/api/v1/validate/file",
            files={"file": ("remarks.csv", source.getvalue().encode("utf-8"), "text/csv")},
            data={"output_format": "csv", "generate_suggestions": "true"},
        )
    assert response.status_code == 200
    consolidated, rejected = response.json()["preview_rows"]
    assert consolidated["Suggestion Source"] == "fallback"
    assert consolidated["Suggestion Notice"] == "Unreadable entries were skipped."
    assert all("\n" not in consolidated[column] and "xyz" not in consolidated[column]
               for column in ("Suggestion 1", "Suggestion 2"))
    assert consolidated["Suggestion 1"] != consolidated["Suggestion 2"]
    assert rejected["Suggestion 1"] == rejected["Suggestion 2"] == ""
    assert "in English" in rejected["Suggestion Notice"]
