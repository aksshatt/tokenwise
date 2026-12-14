import json

import httpx
import pytest

from tokenwise.catalog import default_catalog
from tokenwise.gateway import Completion
from tokenwise.openai_provider import OpenAIProvider


def test_openai_provider_posts_to_responses_and_parses_text_and_usage():
    requests = []

    def respond(request):
        requests.append(request)
        return httpx.Response(
            200,
            json={
                "output": [
                    {
                        "type": "message",
                        "content": [{"type": "output_text", "text": "A corrected sentence."}],
                    }
                ],
                "usage": {"input_tokens": 17, "output_tokens": 5, "total_tokens": 22},
            },
            request=request,
        )

    model = next(model for model in default_catalog() if model.id == "gpt-6-luna")
    provider = OpenAIProvider(
        api_key="test-key",
        catalog=[model.model_copy(update={"id": "codex-light"})],
        transport=httpx.MockTransport(respond),
    )
    try:
        completion = provider.complete("codex-light", "Fix the grammar")
    finally:
        provider.close()

    assert completion == Completion(text="A corrected sentence.", input_tokens=17, output_tokens=5)
    assert len(requests) == 1
    request = requests[0]
    assert request.method == "POST"
    assert request.url == "https://api.openai.com/v1/responses"
    assert request.headers["authorization"] == "Bearer test-key"
    assert json.loads(request.content) == {
        "model": "gpt-6-luna",
        "input": "Fix the grammar",
        "max_output_tokens": 1024,
    }


def test_openai_provider_requires_an_api_key(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)

    with pytest.raises(ValueError, match="Set OPENAI_API_KEY"):
        OpenAIProvider(catalog=default_catalog())


def test_openai_provider_passes_reasoning_effort():
    requests = []
    model = next(model for model in default_catalog() if model.id == "gpt-6-luna")
    provider = OpenAIProvider(
        api_key="test-key",
        catalog=[model],
        transport=httpx.MockTransport(
            lambda request: (
                requests.append(request)
                or httpx.Response(
                    200,
                    json={
                        "output": [],
                        "usage": {"input_tokens": 1, "output_tokens": 1},
                    },
                    request=request,
                )
            )
        ),
    )
    try:
        provider.complete("gpt-6-luna", "hello", "low")
    finally:
        provider.close()

    assert json.loads(requests[0].content)["reasoning"] == {"effort": "low"}


def test_openai_provider_rejects_a_non_openai_model_without_sending_a_request():
    requests = []
    provider = OpenAIProvider(
        api_key="test-key",
        catalog=default_catalog(),
        transport=httpx.MockTransport(lambda request: requests.append(request)),
    )
    try:
        with pytest.raises(ValueError, match="not an OpenAI model"):
            provider.complete("claude-haiku", "hello")
    finally:
        provider.close()

    assert requests == []
