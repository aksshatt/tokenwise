from typing import Protocol

from pydantic import BaseModel

from tokenwise.catalog import Model
from tokenwise.recommender import recommend


class Completion(BaseModel):
    text: str
    input_tokens: int
    output_tokens: int


class Provider(Protocol):
    def complete(self, model_id: str, prompt: str) -> Completion: ...


class GatewayResult(BaseModel):
    text: str
    model_id: str
    cache_hit: bool = False


class Gateway:
    def __init__(self, provider: Provider, catalog: list[Model]) -> None:
        self._provider = provider
        self._catalog = catalog
        self._cache: dict[str, GatewayResult] = {}

    def complete(self, task: str) -> GatewayResult:
        if task in self._cache:
            return self._cache[task].model_copy(update={"cache_hit": True})
        model_id = recommend(task, self._catalog).model_id
        completion = self._provider.complete(model_id, task)
        result = GatewayResult(text=completion.text, model_id=model_id)
        self._cache[task] = result
        return result
