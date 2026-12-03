from tokenwise.catalog import Tier
from tokenwise.classifier import Classification, Effort, classify


def test_grammar_fix_is_lightweight_with_minimal_effort():
    assert classify("Correct the grammar in this paragraph") == Classification(
        category="grammar", tier=Tier.LIGHTWEIGHT, effort=Effort.MINIMAL
    )
