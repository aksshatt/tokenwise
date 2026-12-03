import math

# Rough heuristic for English text and code; real tokenizers vary by vendor.
_CHARS_PER_TOKEN = 4


def estimate_input_tokens(text: str) -> int:
    return math.ceil(len(text) / _CHARS_PER_TOKEN)
