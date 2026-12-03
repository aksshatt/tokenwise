import pytest
from fastapi.testclient import TestClient

from tokenwise import api
from tokenwise.gateway import Completion


class FakeProvider:
    def __init__(self):
        self.calls = []

    def complete(self, model_id, prompt):
        self.calls.append((model_id, prompt))
        return Completion(text="Corrected.", input_tokens=9, output_tokens=3)


@pytest.fixture
def completion_client(monkeypatch, tmp_path):
    fake = FakeProvider()
    monkeypatch.setenv("TOKENWISE_USAGE_DB", str(tmp_path / "usage.db"))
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
