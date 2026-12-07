import os

import httpx

from tokenwise.catalog import Model
from tokenwise.gateway import Completion


class OpenAIProvider:
    def __init__(
        self,
        api_key: str | None = None,
        catalog: list[Model] | None = None,
        *,
        transport: httpx.BaseTransport | None = None,
        base_url: str = "https://api.openai.com",
        max_output_tokens: int = 1024,
    ) -> None:
        self._api_key = api_key or os.environ.get("OPENAI_API_KEY")
        if not self._api_key:
            raise ValueError("Set OPENAI_API_KEY or pass api_key")
        if catalog is None:
            raise ValueError("A model catalog is required")
        self._models = {model.id: model for model in catalog}
        self._max_output_tokens = max_output_tokens
        self._client = httpx.Client(
            base_url=base_url,
            headers={
                "authorization": f"Bearer {self._api_key}",
                "content-type": "application/json",
            },
            timeout=30.0,
            transport=transport,
        )

    def complete(self, model_id: str, prompt: str, effort: str | None = None) -> Completion:
        model = self._models[model_id]
        if model.provider != "openai":
            raise ValueError(f"Model {model_id!r} is not an OpenAI model")
        if not model.api_model_id:
            raise ValueError(f"Model {model_id!r} has no OpenAI API model ID")
        payload = {
            "model": model.api_model_id,
            "input": prompt,
            "max_output_tokens": self._max_output_tokens,
        }
        if effort is not None:
            payload["reasoning"] = {"effort": effort}
        response = self._client.post(
            "/v1/responses",
            json=payload,
        )
        response.raise_for_status()
        result = response.json()
        output = []
        for item in result.get("output", []):
            if item.get("type") != "message":
                continue
            for content in item.get("content", []):
                if content.get("type") == "output_text":
                    output.append(content["text"])
                elif content.get("type") == "refusal":
                    output.append(content["refusal"])
        usage = result["usage"]
        return Completion(
            text="".join(output),
            input_tokens=usage["input_tokens"],
            output_tokens=usage["output_tokens"],
        )

    def close(self) -> None:
        self._client.close()
