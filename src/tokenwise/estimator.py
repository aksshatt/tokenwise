import math

from tokenwise.catalog import Tier

# Rough heuristic for English text and code; real tokenizers vary by vendor.
_CHARS_PER_TOKEN = 4


def estimate_input_tokens(text: str) -> int:
    return math.ceil(len(text) / _CHARS_PER_TOKEN)


# Typical response sizes per tier; v1 heuristics to be replaced by measured history.
_OUTPUT_TOKENS = {Tier.LIGHTWEIGHT: 300, Tier.STANDARD: 1_500, Tier.ADVANCED: 4_000}


def estimate_output_tokens(tier: Tier) -> int:
    return _OUTPUT_TOKENS[tier]
