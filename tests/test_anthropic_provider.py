import httpx

from tokenwise.anthropic_provider import AnthropicProvider
from tokenwise.catalog import Model, Tier
from tokenwise.gateway import Completion


def test_complete_posts_catalog_api_model_and_returns_message_usage():
    model = Model(
        id="claude-haiku",
        provider="anthropic",
        tier=Tier.LIGHTWEIGHT,
        input_per_mtok=1.0,
        output_per_mtok=5.0,
        context_window=200_000,
        effort_levels=["minimal", "low"],
        api_model_id="claude-haiku-5-5",
    )
    requests = []

    def respond(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(
            200,
            json={
                "content": [{"type": "text", "text": "Hello"}],
                "usage": {"input_tokens": 12, "output_tokens": 7},
            },
        )

    provider = AnthropicProvider(
        "test-key",
        [model],
        transport=httpx.MockTransport(respond),
    )

    result = provider.complete("claude-haiku", "Say hello")

    assert requests[0].url == "https://api.anthropic.com/v1/messages"
    assert requests[0].headers["x-api-key"] == "test-key"
    assert requests[0].headers["anthropic-version"] == "2023-06-01"
    assert requests[0].read() == (
        b'{"model":"claude-haiku-5-5","max_tokens":1024,'
        b'"messages":[{"role":"user","content":"Say hello"}]}'
    )
    assert result == Completion(text="Hello", input_tokens=12, output_tokens=7)


def test_complete_maps_minimal_effort_to_anthropic_low():
    requests = []

    def respond(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(
            200,
            json={"content": [], "usage": {"input_tokens": 1, "output_tokens": 1}},
            request=request,
        )

    model = Model(
        id="claude-haiku",
        provider="anthropic",
        tier=Tier.LIGHTWEIGHT,
        input_per_mtok=1.0,
        output_per_mtok=5.0,
        context_window=200_000,
        effort_levels=["minimal", "low"],
        api_model_id="claude-haiku-5-5",
    )
    provider = AnthropicProvider("test-key", [model], transport=httpx.MockTransport(respond))
    try:
        provider.complete("claude-haiku", "hello", "minimal")
    finally:
        provider.close()

    import json

    assert json.loads(requests[0].content)["output_config"] == {"effort": "low"}
