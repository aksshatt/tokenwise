from collections.abc import Callable
from typing import Protocol

from pydantic import BaseModel, PrivateAttr

from tokenwise.catalog import Model, Tier, capable_models
from tokenwise.classifier import Classification, Effort, classify
from tokenwise.estimator import Estimate, estimate_cost
from tokenwise.recommender import recommend
from tokenwise.usage import UsageEntry, UsageLog


class Completion(BaseModel):
    text: str
    input_tokens: int
    output_tokens: int


class Provider(Protocol):
    def complete(self, model_id: str, prompt: str, effort: str | None = None) -> Completion: ...


Validator = Callable[[str, str], bool]
Classifier = Callable[[str], tuple[Classification, float]]


class GatewayResult(BaseModel):
    text: str
    model_id: str
    attempts: list[str]
    validated: bool
    cache_hit: bool = False
    _baseline_usd: float | None = PrivateAttr(default=None)


_TIERS = list(Tier)
_EFFORTS = ["minimal", "low", "medium", "high", "max"]


class Gateway:
    def __init__(
        self,
        provider: Provider,
        catalog: list[Model],
        validator: Validator = lambda task, text: True,
        max_escalations: int = 2,
        usage_log: UsageLog | None = None,
        cache: dict[tuple[str, str], GatewayResult] | None = None,
        provider_name: str | None = "anthropic",
        classifier: Classifier | None = None,
        max_effort: Effort | None = None,
    ) -> None:
        self._usage_log = usage_log
        self._max_escalations = max_escalations
        self._provider = provider
        self._catalog = [
            model for model in catalog if provider_name is None or model.provider == provider_name
        ]
        self._validator = validator
        self._cache = cache if cache is not None else {}
        self._classifier = classifier
        self._max_effort = max_effort

    def complete(self, task: str, user: str = "anonymous") -> GatewayResult:
        cache_key = (user, task)
        if cache_key in self._cache:
            cached = self._cache[cache_key].model_copy(update={"cache_hit": True})
            self._record_cache_hit(user, task, cached)
            return cached
        if self._classifier is None:
            classification, confidence = classify(task), None
        else:
            classification, confidence = self._classifier(task)
        quality_rates = (
            self._usage_log.feedback_success_rates(classification.category)
            if self._usage_log is not None
            else {}
        )
        recommendation = recommend(
            task,
            self._catalog,
            classifier=lambda _: classification,
            confidence=confidence,
            quality_rates=quality_rates,
            max_effort=self._max_effort,
        )
        model_id = recommendation.model_id
        attempts = [model_id]
        completions = [self._complete(model_id, task, recommendation.effort.value)]
        text, validated = completions[-1].text, self._validator(task, completions[-1].text)
        initial_tier = self._model(model_id).tier
        for tier in _TIERS[_TIERS.index(initial_tier) + 1 :]:
            if validated or len(attempts) > self._max_escalations:
                break
            candidates = [
                model
                for model in self._catalog
                if model.tier == tier and self._supports_effort_policy(model)
            ]
            if not candidates:
                continue
            model_id = min(candidates, key=lambda m: m.input_per_mtok + m.output_per_mtok).id
            attempts.append(model_id)
            completions.append(self._complete(model_id, task, recommendation.effort.value))
            text, validated = completions[-1].text, self._validator(task, completions[-1].text)
        result = GatewayResult(text=text, model_id=model_id, attempts=attempts, validated=validated)
        advanced = capable_models(self._catalog, Tier.ADVANCED)
        result._baseline_usd = min(
            (estimate_cost(m, _billed(completions[-1])) for m in advanced), default=None
        )
        if validated:
            self._cache[cache_key] = result
        self._record(user, recommendation.category, attempts, completions, result._baseline_usd)
        return result

    def _record(
        self,
        user: str,
        category: str,
        attempts: list[str],
        completions: list[Completion],
        baseline_usd: float | None,
    ) -> None:
        if self._usage_log is None:
            return
        self._usage_log.record(
            UsageEntry(
                user=user,
                category=category,
                model_id=attempts[-1],
                input_tokens=sum(c.input_tokens for c in completions),
                output_tokens=sum(c.output_tokens for c in completions),
                cost_usd=sum(
                    estimate_cost(self._model(m), _billed(c))
                    for m, c in zip(attempts, completions, strict=True)
                ),
                cache_hit=False,
                escalations=len(attempts) - 1,
            ),
            baseline_usd=baseline_usd,
        )

    def _record_cache_hit(self, user: str, task: str, result: GatewayResult) -> None:
        if self._usage_log is None:
            return
        self._usage_log.record(
            UsageEntry(
                user=user,
                category=classify(task).category,
                model_id=result.model_id,
                input_tokens=0,
                output_tokens=0,
                cost_usd=0.0,
                cache_hit=True,
                escalations=0,
            ),
            baseline_usd=result._baseline_usd,
        )

    def _model(self, model_id: str) -> Model:
        return next(m for m in self._catalog if m.id == model_id)

    def _supports_effort_policy(self, model: Model) -> bool:
        if self._max_effort is None:
            return True
        maximum = _EFFORTS.index(self._max_effort.value)
        return any(
            level in model.effort_levels and _EFFORTS.index(level) <= maximum for level in _EFFORTS
        )

    def _complete(self, model_id: str, task: str, requested_effort: str) -> Completion:
        model = self._model(model_id)
        supported = [
            level
            for level in _EFFORTS
            if level in model.effort_levels
            and (
                self._max_effort is None
                or _EFFORTS.index(level) <= _EFFORTS.index(self._max_effort.value)
            )
        ]
        requested_index = _EFFORTS.index(requested_effort)
        effort = next(
            (level for level in supported if _EFFORTS.index(level) >= requested_index),
            supported[-1],
        )
        return self._provider.complete(model_id, task, effort)


def _billed(completion: Completion) -> Estimate:
    return Estimate(
        input_tokens=completion.input_tokens,
        output_tokens=completion.output_tokens,
        reasoning_tokens=0,
    )
