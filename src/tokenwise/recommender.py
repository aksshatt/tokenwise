from collections.abc import Callable

from pydantic import BaseModel, Field

from tokenwise.catalog import Model, Tier, capable_models
from tokenwise.classifier import Classification, Effort, classify
from tokenwise.estimator import (
    Estimate,
    estimate_cost,
    estimate_input_tokens,
    estimate_output_tokens,
    estimate_reasoning_tokens,
)


class NoCapableModelError(Exception):
    def __init__(self, tier: Tier) -> None:
        super().__init__(f"No model in the catalog meets the {tier} tier")


class NoContextWindowModelError(Exception):
    def __init__(self, input_tokens: int) -> None:
        super().__init__(f"No capable model can fit the estimated input of {input_tokens} tokens")


class ModelAlternative(BaseModel):
    model_id: str
    tier: Tier
    effort: Effort
    estimated_cost_usd: float


class Recommendation(BaseModel):
    category: str
    tier: Tier
    complexity: int
    effort: Effort
    model_id: str
    estimate: Estimate
    estimated_cost_usd: float
    alternatives: list[ModelAlternative] = Field(default_factory=list)
    confidence: float | None = None


_EFFORT_ORDER = list(Effort)
_CONFIDENCE_THRESHOLD = 0.7


def _supported_effort(requested: Effort, levels: list[str]) -> Effort:
    """Nearest supported level at or above the request, else the highest supported."""
    supported = [e for e in _EFFORT_ORDER if e in levels]
    at_or_above = (e for e in supported if _EFFORT_ORDER.index(e) >= _EFFORT_ORDER.index(requested))
    return next(at_or_above, supported[-1])


def recommend(
    task: str,
    catalog: list[Model],
    classifier: Callable[[str], Classification] = classify,
    confidence: float | None = None,
    quality_rates: dict[str, float] | None = None,
    max_effort: Effort | None = None,
) -> Recommendation:
    classification = classifier(task)
    if confidence is not None and confidence < _CONFIDENCE_THRESHOLD:
        tiers = list(Tier)
        current = tiers.index(classification.tier)
        classification = classification.model_copy(
            update={"tier": tiers[min(current + 1, len(tiers) - 1)]}
        )
    if max_effort is not None and _EFFORT_ORDER.index(classification.effort) > _EFFORT_ORDER.index(
        max_effort
    ):
        classification = classification.model_copy(update={"effort": max_effort})
    estimate = Estimate(
        input_tokens=estimate_input_tokens(task),
        output_tokens=estimate_output_tokens(classification.tier),
        reasoning_tokens=estimate_reasoning_tokens(classification.effort),
    )
    tier_candidates = capable_models(catalog, classification.tier)
    if max_effort is not None:
        tier_candidates = [
            model
            for model in tier_candidates
            if any(
                level in model.effort_levels
                and _EFFORT_ORDER.index(level) <= _EFFORT_ORDER.index(max_effort)
                for level in _EFFORT_ORDER
            )
        ]
    if not tier_candidates:
        raise NoCapableModelError(classification.tier)
    candidates = [
        model for model in tier_candidates if model.context_window >= estimate.input_tokens
    ]
    if not candidates:
        raise NoContextWindowModelError(estimate.input_tokens)

    def plan(model: Model) -> Recommendation:
        effort = _supported_effort(classification.effort, model.effort_levels)
        adjusted = estimate.model_copy(
            update={"reasoning_tokens": estimate_reasoning_tokens(effort)}
        )
        return Recommendation(
            category=classification.category,
            tier=classification.tier,
            complexity=classification.complexity,
            effort=effort,
            model_id=model.id,
            estimate=adjusted,
            estimated_cost_usd=estimate_cost(model, adjusted),
            confidence=confidence,
        )

    rates = quality_rates or {}
    default_rate = max(rates.values(), default=1.0)
    plans = sorted(
        map(plan, candidates),
        key=lambda candidate: (
            candidate.estimated_cost_usd / rates.get(candidate.model_id, default_rate)
        ),
    )
    best, *remaining = plans
    return best.model_copy(
        update={
            "alternatives": [
                ModelAlternative(
                    model_id=alternative.model_id,
                    tier=alternative.tier,
                    effort=alternative.effort,
                    estimated_cost_usd=alternative.estimated_cost_usd,
                )
                for alternative in remaining[:3]
            ]
        }
    )
