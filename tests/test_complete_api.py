import sqlite3
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from tokenwise import api
from tokenwise.classifier import classify
from tokenwise.gateway import Completion
from tokenwise.usage import UsageLog


class FakeProvider:
    def __init__(self):
        self.calls = []
        self.efforts = []

    def complete(self, model_id, prompt, effort=None):
        self.calls.append((model_id, prompt))
        self.efforts.append(effort)
        return Completion(text="Corrected.", input_tokens=9, output_tokens=3)


@pytest.fixture
def completion_client(monkeypatch, tmp_path):
    fake = FakeProvider()
    monkeypatch.setenv("TOKENWISE_USAGE_DB", str(tmp_path / "usage.db"))
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setitem(api.app.dependency_overrides, api.get_provider, lambda: fake)
    with TestClient(api.app) as client:
        yield client, fake


def test_complete_routes_task_to_injected_provider(completion_client):
    client, provider = completion_client
    task = "Correct the grammar in this paragraph"
    response = client.post("/v1/complete", json={"task": task, "user": "priya"})

    assert response.status_code == 200
    assert provider.calls == [("claude-haiku", task)]
    assert response.json() == {
        "text": "Corrected.",
        "model_id": "claude-haiku",
        "attempts": ["claude-haiku"],
        "validated": True,
        "cache_hit": False,
    }


def test_complete_uses_openai_catalog_when_only_openai_is_configured(
    completion_client, monkeypatch
):
    client, provider = completion_client
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    task = "Correct the grammar in this paragraph"

    response = client.post("/v1/complete", json={"task": task, "user": "priya"})

    assert response.status_code == 200
    assert provider.calls == [("gpt-6-luna", task)]
    assert response.json()["model_id"] == "gpt-6-luna"


def test_complete_returns_service_unavailable_without_provider_key(monkeypatch, tmp_path):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setenv("TOKENWISE_USAGE_DB", str(tmp_path / "usage.db"))

    with TestClient(api.app, raise_server_exceptions=False) as client:
        response = client.post(
            "/v1/complete", json={"task": "Correct the grammar", "user": "priya"}
        )

    assert response.status_code == 503
    assert response.json() == {"detail": "Set ANTHROPIC_API_KEY or OPENAI_API_KEY"}


def test_complete_does_not_call_provider_when_allowlist_matches_no_models(
    completion_client, monkeypatch
):
    client, provider = completion_client
    monkeypatch.setenv("TOKENWISE_ALLOWED_MODELS", "disabled-model")

    response = client.post(
        "/v1/complete",
        json={"task": "Correct the grammar in this paragraph", "user": "priya"},
    )

    assert response.status_code == 403
    assert response.json() == {"detail": "No allowed model meets this task's requirements"}
    assert provider.calls == []


def test_complete_passes_server_maximum_effort_to_provider(completion_client, monkeypatch):
    client, provider = completion_client
    monkeypatch.setenv("TOKENWISE_MAX_EFFORT", "low")

    response = client.post(
        "/v1/complete",
        json={"task": "Design a distributed system architecture", "user": "priya"},
    )

    assert response.status_code == 200
    assert provider.efforts == ["low"]


def test_complete_applies_category_specific_effort_cap(completion_client, monkeypatch):
    client, provider = completion_client
    monkeypatch.setenv("TOKENWISE_MAX_EFFORT_BY_CATEGORY", '{"architecture":"medium"}')

    response = client.post(
        "/v1/complete",
        json={"task": "Design a distributed system architecture", "user": "priya"},
    )

    assert response.status_code == 200
    assert provider.efforts == ["medium"]


def test_complete_escalates_when_json_output_is_invalid(completion_client, monkeypatch):
    class SequenceProvider:
        def __init__(self):
            self.replies = iter(["{invalid}", '{"ok": true}'])
            self.calls = []

        def complete(self, model_id, prompt, effort=None):
            self.calls.append(model_id)
            return Completion(text=next(self.replies), input_tokens=9, output_tokens=3)

    provider = SequenceProvider()
    monkeypatch.setitem(api.app.dependency_overrides, api.get_provider, lambda: provider)
    monkeypatch.setattr(
        api,
        "default_hybrid",
        lambda: SimpleNamespace(classify_with_confidence=lambda task: (classify(task), 0.9)),
    )

    response = completion_client[0].post(
        "/v1/complete", json={"task": "Return valid JSON", "user": "priya"}
    )

    assert response.status_code == 200
    assert response.json()["text"] == '{"ok": true}'
    assert response.json()["attempts"] == ["claude-sonnet", "claude-opus"]
    assert provider.calls == ["claude-sonnet", "claude-opus"]


def test_complete_records_usage_in_configured_database(completion_client, tmp_path):
    client, _ = completion_client
    response = client.post("/v1/complete", json={"task": "Correct the grammar", "user": "priya"})

    assert response.status_code == 200
    path = tmp_path / "usage.db"
    assert path.is_file()
    (entry,) = UsageLog(path).entries()
    assert (entry.user, entry.model_id, entry.input_tokens, entry.output_tokens) == (
        "priya",
        "claude-haiku",
        9,
        3,
    )


def test_repeat_completion_is_served_from_cache_and_logged(completion_client, tmp_path):
    client, provider = completion_client
    payload = {"task": "Correct the grammar", "user": "priya", "cache": True}

    client.post("/v1/complete", json=payload).raise_for_status()
    repeat = client.post("/v1/complete", json=payload)

    assert repeat.json()["cache_hit"] is True
    assert len(provider.calls) == 1
    first, second = UsageLog(tmp_path / "usage.db").entries()
    assert first.cost_usd > 0
    assert second.cache_hit and second.cost_usd == 0


def test_complete_does_not_cache_responses_by_default(completion_client):
    client, provider = completion_client
    payload = {"task": "Correct the grammar", "user": "priya"}

    first = client.post("/v1/complete", json=payload)
    second = client.post("/v1/complete", json=payload)

    assert first.status_code == second.status_code == 200
    assert first.json()["cache_hit"] is False
    assert second.json()["cache_hit"] is False
    assert len(provider.calls) == 2


def test_usage_reports_spend_for_each_user_and_final_model(completion_client):
    client, _ = completion_client
    client.post(
        "/v1/complete", json={"task": "Correct the grammar", "user": "ada"}
    ).raise_for_status()
    cost = (9 + 3 * 5) / 1_000_000
    assert client.get("/v1/usage/by-user").json() == {"ada": cost}
    assert client.get("/v1/usage/by-model").json() == {"claude-haiku": cost}


def test_feedback_is_recorded_without_storing_prompt_content(completion_client, tmp_path):
    client, _ = completion_client
    response = client.post(
        "/v1/feedback",
        json={
            "user": "priya",
            "model_id": "claude-haiku",
            "category": "grammar",
            "helpful": False,
            "retried": True,
        },
    )

    assert response.status_code == 201
    assert response.json() == {"recorded": True}
    with sqlite3.connect(tmp_path / "usage.db") as db:
        row = db.execute(
            "SELECT user, model_id, category, helpful, retried FROM feedback"
        ).fetchone()
    assert row == ("priya", "claude-haiku", "grammar", 0, 1)


def test_savings_prices_one_answer_per_request_including_cache_hits(completion_client):
    client, _ = completion_client
    task = {"task": "Correct the grammar", "user": "priya", "cache": True}
    for _ in range(2):
        client.post("/v1/complete", json=task).raise_for_status()
    report = client.get("/v1/usage/savings").json()
    baseline = 2 * (9 * 15 + 3 * 75) / 1_000_000
    actual = (9 + 3 * 5) / 1_000_000
    assert report == {
        "compared_requests": 2,
        "unpriced_requests": 0,
        "baseline_usd": baseline,
        "actual_usd": actual,
        "savings_usd": baseline - actual,
    }
