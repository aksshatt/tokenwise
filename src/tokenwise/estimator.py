import math

from tokenwise.catalog import Tier
from tokenwise.classifier import Effort

# Rough heuristic for English text and code; real tokenizers vary by vendor.
_CHARS_PER_TOKEN = 4


def estimate_input_tokens(text: str) -> int:
    return math.ceil(len(text) / _CHARS_PER_TOKEN)


# Typical response sizes per tier; v1 heuristics to be replaced by measured history.
_OUTPUT_TOKENS = {Tier.LIGHTWEIGHT: 300, Tier.STANDARD: 1_500, Tier.ADVANCED: 4_000}


def estimate_output_tokens(tier: Tier) -> int:
    return _OUTPUT_TOKENS[tier]


# Thinking-token budgets per effort level; v1 heuristics.
_REASONING_TOKENS = {
    Effort.MINIMAL: 0,
    Effort.LOW: 1_000,
    Effort.MEDIUM: 4_000,
    Effort.HIGH: 16_000,
    Effort.MAX: 32_000,
}


def estimate_reasoning_tokens(effort: Effort) -> int:
    return _REASONING_TOKENS[effort]
