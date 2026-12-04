from collections import Counter
from pathlib import Path

import yaml

KEY = Path(__file__).parents[1] / "src/tokenwise/data/grammar_eval.yaml"


def test_grammar_answer_key_has_fifty_distinct_balanced_cases():
    cases = yaml.safe_load(KEY.read_text())
    assert len(cases) == len({c["id"] for c in cases}) == len({c["text"] for c in cases}) == 50
    assert Counter(c["category"] for c in cases) == {
        "agreement": 10,
        "verb_form": 10,
        "punctuation": 10,
        "meaning": 10,
        "unchanged": 10,
    }
    for c in cases:
        assert c["accepted"] and all(isinstance(a, str) and a.strip() for a in c["accepted"])
        assert (c["text"] in c["accepted"]) == (c["category"] == "unchanged")
