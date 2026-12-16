import pytest

from tokenwise.catalog import Model, Tier
from tokenwise.classifier import Effort, profile
from tokenwise.estimator import (
    Estimate,
    estimate_cost,
    estimate_input_tokens,
    estimate_reasoning_tokens,
)
from tokenwise.recommender import NoCapableModelError, NoContextWindowModelError, recommend


def _model(id: str, tier: Tier, input_price: float, output_price: float) -> Model:
    return Model(
        id=id,
        provider="acme",
        tier=tier,
        input_per_mtok=input_price,
        output_per_mtok=output_price,
        context_window=200_000,
        effort_levels=["minimal", "low", "medium", "high", "max"],
    )


def test_recommends_cheapest_model_that_meets_the_task_tier():
    catalog = [
        _model("big", Tier.ADVANCED, 15.0, 75.0),
        _model("mid", Tier.STANDARD, 3.0, 15.0),
        _model("small", Tier.LIGHTWEIGHT, 1.0, 5.0),
    ]

    assert recommend("Fix a simple UI bug on the login button", catalog).model_id == "mid"


def test_recommendation_includes_three_next_cheapest_capable_models():
    catalog = [_model(f"model-{price}", Tier.STANDARD, price, price) for price in range(5, 0, -1)]

    result = recommend("Generate documentation", catalog)

    assert result.model_id == "model-1"
    assert [alternative.model_id for alternative in result.alternatives] == [
        "model-2",
        "model-3",
        "model-4",
    ]
    assert all(
        alternative.estimated_cost_usd > result.estimated_cost_usd
        for alternative in result.alternatives
    )


def test_recommendation_skips_models_that_cannot_fit_estimated_input():
    too_small = _model("too-small", Tier.LIGHTWEIGHT, 0.1, 0.5).model_copy(
        update={"context_window": 10}
    )
    fits = _model("fits", Tier.LIGHTWEIGHT, 10.0, 50.0).model_copy(update={"context_window": 1_000})
    task = "Correct grammar " + "word " * 40

    result = recommend(task, [too_small, fits])

    assert result.model_id == "fits"
    assert [alternative.model_id for alternative in result.alternatives] == []


def test_recommendation_fails_when_no_capable_model_fits_input():
    too_small = _model("too-small", Tier.LIGHTWEIGHT, 0.1, 0.5).model_copy(
        update={"context_window": 10}
    )

    with pytest.raises(NoContextWindowModelError, match="estimated input"):
        recommend("Correct grammar " + "word " * 40, [too_small])


def test_low_classifier_confidence_raises_the_minimum_tier_once():
    standard = _model("standard", Tier.STANDARD, 1.0, 5.0)
    advanced = _model("advanced", Tier.ADVANCED, 15.0, 75.0)

    result = recommend(
        "Generate documentation",
        [standard, advanced],
        classifier=lambda task: profile("documentation"),
        confidence=0.6,
    )

    assert result.tier == Tier.ADVANCED
    assert result.model_id == "advanced"
    assert result.confidence == 0.6


def test_ranks_candidates_by_cost_at_their_supported_effort():
    expensive_minimum = _model("high-effort", Tier.STANDARD, 1, 1).model_copy(
        update={"effort_levels": ["high"]}
    )
    flexible = _model("flexible", Tier.STANDARD, 2, 2)
    assert recommend("Correct grammar", [expensive_minimum, flexible]).model_id == "flexible"


def test_recommendation_carries_classification_estimate_and_cost():
    catalog = [_model("small", Tier.LIGHTWEIGHT, 1.0, 5.0)]
    task = "Correct the grammar in this paragraph"

    result = recommend(task, catalog)

    assert result.category == "grammar"
    assert result.tier == Tier.LIGHTWEIGHT
    assert result.effort == Effort.MINIMAL
    assert result.estimate == Estimate(
        input_tokens=estimate_input_tokens(task), output_tokens=300, reasoning_tokens=0
    )
    assert result.estimated_cost_usd == estimate_cost(catalog[0], result.estimate)
    assert result.complexity == 1


def test_raises_clear_error_when_no_model_meets_the_tier():
    catalog = [_model("small", Tier.LIGHTWEIGHT, 1.0, 5.0)]

    with pytest.raises(NoCapableModelError, match="advanced"):
        recommend("Design distributed system architecture", catalog)


def test_effort_is_raised_to_the_nearest_level_the_model_supports():
    big = _model("big", Tier.ADVANCED, 15.0, 75.0).model_copy(
        update={"effort_levels": ["low", "medium", "high"]}
    )

    assert recommend("Correct the grammar in this paragraph", [big]).effort == Effort.LOW


def test_effort_falls_back_to_highest_supported_when_request_is_above_all():
    capped = _model("capped", Tier.ADVANCED, 15.0, 75.0).model_copy(
        update={"effort_levels": ["low", "medium"]}
    )

    result = recommend("Design distributed system architecture", [capped])

    assert result.effort == Effort.MEDIUM


def test_reasoning_estimate_follows_the_clamped_effort():
    big = _model("big", Tier.ADVANCED, 15.0, 75.0).model_copy(
        update={"effort_levels": ["low", "medium", "high"]}
    )

    result = recommend("Correct the grammar in this paragraph", [big])

    assert result.estimate.reasoning_tokens == estimate_reasoning_tokens(Effort.LOW)


def test_max_effort_policy_caps_requested_reasoning_effort():
    advanced = _model("advanced", Tier.ADVANCED, 15.0, 75.0)

    result = recommend(
        "Design a distributed system architecture",
        [advanced],
        max_effort=Effort.LOW,
    )

    assert result.effort == Effort.LOW
    assert result.estimate.reasoning_tokens == estimate_reasoning_tokens(Effort.LOW)


def test_recommend_uses_the_supplied_classifier():
    catalog = [
        _model("big", Tier.ADVANCED, 15.0, 75.0),
        _model("small", Tier.LIGHTWEIGHT, 1.0, 5.0),
    ]

    result = recommend("anything", catalog, classifier=lambda task: profile("architecture"))

    assert result.category == "architecture"
    assert result.model_id == "big"
