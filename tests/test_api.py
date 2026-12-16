from contextlib import closing
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from tokenwise import api
from tokenwise.classifier import profile
from tokenwise.usage import UsageLog

app = api.app


@pytest.fixture(autouse=True)
def clear_provider_api_keys(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)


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
    assert body["complexity"] == 1
    assert body["model_id"] == "claude-haiku"
    assert body["effort"] == "minimal"


def test_analyze_ranks_models_using_category_feedback(monkeypatch, tmp_path):
    usage_path = tmp_path / "usage.db"
    monkeypatch.setenv("TOKENWISE_USAGE_DB", str(usage_path))
    monkeypatch.setattr(
        api,
        "default_hybrid",
        lambda: SimpleNamespace(
            classify_with_confidence=lambda task: (profile("documentation"), 1.0)
        ),
    )
    with closing(UsageLog(usage_path)) as log:
        for _ in range(5):
            log.record_feedback(
                user="priya",
                model_id="claude-sonnet",
                category="documentation",
                helpful=False,
                retried=True,
            )
            log.record_feedback(
                user="rohan",
                model_id="claude-opus",
                category="documentation",
                helpful=True,
                retried=False,
            )

    response = TestClient(app).post(
        "/v1/analyze", json={"task": "Generate documentation for this module"}
    )

    assert response.status_code == 200
    assert response.json()["model_id"] == "claude-opus"


def test_analyze_blocks_tasks_when_allowlist_has_no_capable_model(monkeypatch):
    monkeypatch.setenv("TOKENWISE_ALLOWED_MODELS", "disabled-model")

    response = TestClient(app).post(
        "/v1/analyze", json={"task": "Correct the grammar in this paragraph"}
    )

    assert response.status_code == 403
    assert response.json() == {"detail": "No allowed model meets this task's requirements"}


def test_analyze_recommends_only_models_in_the_allowlist(monkeypatch):
    monkeypatch.setenv("TOKENWISE_ALLOWED_MODELS", "claude-opus")

    response = TestClient(app).post(
        "/v1/analyze", json={"task": "Correct the grammar in this paragraph"}
    )

    assert response.status_code == 200
    assert response.json()["model_id"] == "claude-opus"
    assert all(
        alternative["model_id"] == "claude-opus" for alternative in response.json()["alternatives"]
    )


def test_analyze_applies_server_maximum_effort(monkeypatch):
    monkeypatch.setenv("TOKENWISE_MAX_EFFORT", "low")

    response = TestClient(app).post(
        "/v1/analyze", json={"task": "Design a distributed system architecture"}
    )

    assert response.status_code == 200
    assert response.json()["effort"] == "low"


def test_analyze_applies_category_specific_effort_cap(monkeypatch):
    monkeypatch.setenv("TOKENWISE_MAX_EFFORT_BY_CATEGORY", '{"architecture":"medium"}')
    monkeypatch.setattr(
        api,
        "default_hybrid",
        lambda: SimpleNamespace(
            classify_with_confidence=lambda task: (profile("architecture"), 0.9)
        ),
    )

    response = TestClient(app).post(
        "/v1/analyze", json={"task": "Design a distributed system architecture"}
    )

    assert response.status_code == 200
    assert response.json()["category"] == "architecture"
    assert response.json()["effort"] == "medium"


def test_category_effort_cap_does_not_apply_to_other_categories(monkeypatch):
    monkeypatch.setenv("TOKENWISE_MAX_EFFORT_BY_CATEGORY", '{"grammar":"minimal"}')
    monkeypatch.setattr(
        api,
        "default_hybrid",
        lambda: SimpleNamespace(
            classify_with_confidence=lambda task: (profile("architecture"), 0.9)
        ),
    )

    response = TestClient(app).post(
        "/v1/analyze", json={"task": "Design a distributed system architecture"}
    )

    assert response.status_code == 200
    assert response.json()["effort"] == "high"


def test_prompt_optimizer_endpoint_returns_reviewable_result():
    prompt = "Please update the README. Please update the README."

    response = TestClient(app).post("/v1/optimize", json={"prompt": prompt})

    assert response.status_code == 200
    body = response.json()
    assert body["original"] == prompt
    assert body["proposed"] == "Update the README."
    assert body["optimized"] == "Update the README."
    assert body["requirements"] == ["Update the README"]
    assert body["proposed_requirements"] == body["requirements"]
    assert body["accepted"] is True
    assert body["tokens_saved"] > 0
    assert "+Update the README." in body["diff"]


def test_prompt_optimizer_endpoint_rejects_blank_prompts():
    response = TestClient(app).post("/v1/optimize", json={"prompt": "   "})

    assert response.status_code == 422


def test_analyze_rejects_blank_task():
    response = TestClient(app).post("/v1/analyze", json={"task": "   "})

    assert response.status_code == 422


def test_analyze_rejects_input_larger_than_every_model_context_window(monkeypatch):
    model = api.default_catalog()[0].model_copy(update={"context_window": 1})
    monkeypatch.setattr(api, "default_catalog", lambda: [model])

    response = TestClient(app).post("/v1/analyze", json={"task": "Correct the grammar"})

    assert response.status_code == 422
    assert response.json() == {"detail": "No capable model can fit the estimated input of 5 tokens"}


def test_analyze_returns_client_error_when_catalog_has_no_model_for_task_tier(monkeypatch):
    model = api.default_catalog()[1]
    monkeypatch.setattr(api, "default_catalog", lambda: [model])
    monkeypatch.setattr(
        api,
        "default_hybrid",
        lambda: SimpleNamespace(
            classify_with_confidence=lambda task: (profile("architecture"), 0.9)
        ),
    )

    response = TestClient(app).post(
        "/v1/analyze", json={"task": "Design distributed system architecture"}
    )

    assert response.status_code == 422
    assert response.json() == {"detail": "No model in the catalog meets the advanced tier"}


def test_analyze_surfaces_confidence_and_bumps_tier_when_it_is_low(monkeypatch):
    monkeypatch.setattr(
        api,
        "default_hybrid",
        lambda: SimpleNamespace(
            classify_with_confidence=lambda task: (profile("documentation"), 0.6)
        ),
    )

    response = TestClient(app).post("/v1/analyze", json={"task": "Generate documentation"})

    assert response.status_code == 200
    body = response.json()
    assert body["confidence"] == 0.6
    assert body["tier"] == "advanced"
    assert body["model_id"] == "claude-opus"


def test_analyze_uses_ml_classifier_for_wording_the_rules_miss():
    response = TestClient(app).post(
        "/v1/analyze", json={"task": "Please proofread this paragraph for spelling mistakes"}
    )

    assert response.json()["category"] == "grammar"


def test_context_endpoint_returns_ranked_files_within_token_budget():
    response = TestClient(app).post(
        "/v1/context",
        json={
            "task": "Fix grammar validation in the API",
            "files": [
                {"path": "README.md", "content": "How to install and run the service."},
                {
                    "path": "src/tokenwise/api.py",
                    "content": "Validate API requests and report grammar errors.",
                },
            ],
            "token_budget": 20,
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert [file["path"] for file in body["selected_files"]] == ["src/tokenwise/api.py"]
    assert body["omitted_paths"] == ["README.md"]
    assert body["estimated_tokens"] <= body["token_budget"] == 20


def test_context_endpoint_rejects_negative_token_budget():
    response = TestClient(app).post(
        "/v1/context",
        json={"task": "Fix grammar", "files": [], "token_budget": -1},
    )

    assert response.status_code == 422


def test_history_endpoint_flags_large_json_without_calling_a_provider():
    history = "[" + '{"record":1},' * 2_999 + '{"record":1}]'

    response = TestClient(app).post("/v1/history/review", json={"history": history})

    assert response.status_code == 200
    assert response.json() == {
        "estimated_tokens": (len(history) + 3) // 4,
        "content_kind": "json",
        "oversized": True,
        "suggestion": "Keep only the relevant objects or fields and remove repeated records.",
    }
