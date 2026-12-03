from fastapi.testclient import TestClient

from tokenwise.api import app


def test_health_returns_ok():
    response = TestClient(app).get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_analyze_returns_recommendation_from_default_catalog():
    response = TestClient(app).post(
        "/v1/analyze", json={"task": "Correct the grammar in this paragraph"}
    )

    assert response.status_code == 200
    body = response.json()
    assert body["category"] == "grammar"
    assert body["model_id"] == "claude-haiku"
    assert body["effort"] == "minimal"


def test_analyze_rejects_blank_task():
    response = TestClient(app).post("/v1/analyze", json={"task": "   "})

    assert response.status_code == 422
