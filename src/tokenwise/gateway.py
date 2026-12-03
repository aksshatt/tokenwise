from collections.abc import Callable
from typing import Protocol

from pydantic import BaseModel

from tokenwise.catalog import Model, Tier, capable_models
from tokenwise.recommender import recommend


class Completion(BaseModel):
    text: str
    input_tokens: int
    output_tokens: int


class Provider(Protocol):
    def complete(self, model_id: str, prompt: str) -> Completion: ...


Validator = Callable[[str, str], bool]


class GatewayResult(BaseModel):
    text: str
    model_id: str
    attempts: list[str]
    validated: bool
    cache_hit: bool = False


_TIERS = list(Tier)


class Gateway:
    def __init__(
        self,
        provider: Provider,
        catalog: list[Model],
        validator: Validator = lambda task, text: True,
        max_escalations: int = 2,
    ) -> None:
        self._max_escalations = max_escalations
        self._provider = provider
        self._catalog = catalog
        self._validator = validator
        self._cache: dict[str, GatewayResult] = {}

    def complete(self, task: str) -> GatewayResult:
        if task in self._cache:
            return self._cache[task].model_copy(update={"cache_hit": True})
        recommendation = recommend(task, self._catalog)
        model_id = recommendation.model_id
        attempts = [model_id]
        text, validated = self._attempt(model_id, task)
        tier = recommendation.tier
        while not validated and tier != _TIERS[-1] and len(attempts) <= self._max_escalations:
            tier = _TIERS[_TIERS.index(tier) + 1]
            model_id = self._cheapest(tier).id
            attempts.append(model_id)
            text, validated = self._attempt(model_id, task)
        result = GatewayResult(text=text, model_id=model_id, attempts=attempts, validated=validated)
        if validated:
            self._cache[task] = result
        return result

    def _attempt(self, model_id: str, task: str) -> tuple[str, bool]:
        text = self._provider.complete(model_id, task).text
        return text, self._validator(task, text)

    def _cheapest(self, tier: Tier) -> Model:
        return min(
            capable_models(self._catalog, tier),
            key=lambda m: m.input_per_mtok + m.output_per_mtok,
        )
