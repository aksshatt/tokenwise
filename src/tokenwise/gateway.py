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


class Gateway:
    def __init__(self, provider: Provider, catalog: list[Model]) -> None:
        self._provider = provider
        self._catalog = catalog

    def complete(self, task: str) -> GatewayResult:
        model_id = recommend(task, self._catalog).model_id
        completion = self._provider.complete(model_id, task)
        return GatewayResult(text=completion.text, model_id=model_id)
