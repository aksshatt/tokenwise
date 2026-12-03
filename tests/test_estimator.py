from tokenwise.catalog import Tier
from tokenwise.classifier import Effort
from tokenwise.estimator import (
    estimate_input_tokens,
    estimate_output_tokens,
    estimate_reasoning_tokens,
)


def test_input_tokens_are_about_four_characters_each_rounded_up():
    assert estimate_input_tokens("a" * 9) == 3


def test_output_tokens_scale_with_tier():
    assert estimate_output_tokens(Tier.LIGHTWEIGHT) < estimate_output_tokens(Tier.STANDARD)
    assert estimate_output_tokens(Tier.STANDARD) < estimate_output_tokens(Tier.ADVANCED)


def test_reasoning_tokens_are_zero_at_minimal_and_grow_with_effort():
    budgets = [estimate_reasoning_tokens(effort) for effort in Effort]

    assert budgets[0] == 0
    assert budgets == sorted(budgets)
    assert len(set(budgets)) == len(budgets)
