import os

import httpx

from tokenwise.catalog import Model
from tokenwise.gateway import Completion


class AnthropicProvider:
    def __init__(
        self,
        api_key: str | None = None,
        catalog: list[Model] | None = None,
        *,
        transport: httpx.BaseTransport | None = None,
        base_url: str = "https://api.anthropic.com",
        max_tokens: int = 1024,
    ) -> None:
        self._api_key = api_key or os.environ.get("ANTHROPIC_API_KEY")
        if not self._api_key:
            raise ValueError("Set ANTHROPIC_API_KEY or pass api_key")
        if catalog is None:
            raise ValueError("A model catalog is required")
        self._models = {model.id: model for model in catalog}
        self._max_tokens = max_tokens
        self._client = httpx.Client(
            base_url=base_url,
            headers={
                "x-api-key": self._api_key,
                "anthropic-version": "2023-06-01",
                "content-type": "application/json",
            },
            timeout=30.0,
            transport=transport,
        )

    def complete(self, model_id: str, prompt: str, effort: str | None = None) -> Completion:
        model = self._models[model_id]
        if model.provider != "anthropic":
            raise ValueError(f"Model {model_id!r} is not an Anthropic model")
        if not model.api_model_id:
            raise ValueError(f"Model {model_id!r} has no Anthropic API model ID")
        payload = {
            "model": model.api_model_id,
            "max_tokens": self._max_tokens,
            "messages": [{"role": "user", "content": prompt}],
        }
        if effort is not None:
            payload["output_config"] = {"effort": "low" if effort == "minimal" else effort}
        response = self._client.post(
            "/v1/messages",
            json=payload,
        )
        response.raise_for_status()
        message = response.json()
        text = "".join(block["text"] for block in message["content"] if block.get("type") == "text")
        return Completion(
            text=text,
            input_tokens=message["usage"]["input_tokens"],
            output_tokens=message["usage"]["output_tokens"],
        )

    def close(self) -> None:
        self._client.close()
