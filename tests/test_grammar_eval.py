import json
from collections import Counter
from pathlib import Path

import pytest
import yaml

from tokenwise.cli import main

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


def save_run(path, model_id, edits=None):
    edits = edits or {}
    cases = yaml.safe_load(KEY.read_text())
    path.write_text(
        json.dumps(
            {
                "model_id": model_id,
                "responses": [
                    {
                        "id": c["id"],
                        "answer": edits.get(c["id"], c["accepted"][0]),
                        "input_tokens": 20,
                        "output_tokens": 10,
                    }
                    for c in cases
                ],
            }
        )
    )


def test_score_grammar_compares_alternatives_meaning_and_cost(tmp_path, capsys):
    light, standard = tmp_path / "light.json", tmp_path / "standard.json"
    save_run(
        light,
        "claude-haiku",
        {
            "punctuation-02": "The fuse blew; the hallway went dark.",
            "meaning-02": "Unlock the gate when the bell stops.",
            "unchanged-04": "The dog wagged it\u2019s tail.",
        },
    )
    save_run(standard, "claude-sonnet")
    assert main(["score-grammar", str(light), str(standard)]) == 0
    report = json.loads(capsys.readouterr().out)
    low = report["lightweight"]
    assert low["correct"] == 48 and report["standard"]["correct"] == 50
    assert low["missed_ids"] == ["meaning-02", "unchanged-04"]
    assert low["correct_by_category"]["meaning"] == 9
    assert (low["input_tokens"], low["output_tokens"]) == (1000, 500)
    assert low["estimated_cost_usd"] == 0.0035
    assert report["standard"]["estimated_cost_usd"] == 0.0105
    assert report["relative_score"] == 0.96 and report["meets_target"] is True


@pytest.mark.parametrize("change", ["missing", "duplicate", "unknown"])
def test_rejects_runs_without_exactly_one_response_per_case(tmp_path, capsys, change):
    light, standard = tmp_path / "light.json", tmp_path / "standard.json"
    save_run(light, "claude-haiku")
    save_run(standard, "claude-sonnet")
    run = json.loads(light.read_text())
    answers = run["responses"]
    if change == "missing":
        answers.pop()
    elif change == "duplicate":
        answers.append(answers[0])
    else:
        answers[-1]["id"] = "unknown"
    light.write_text(json.dumps(run))
    assert main(["score-grammar", str(light), str(standard)]) == 2
    assert "exactly one response per case" in capsys.readouterr().err


def test_introductory_comma_preserves_the_quoted_question(tmp_path, capsys):
    light, standard = tmp_path / "light.json", tmp_path / "standard.json"
    save_run(light, "claude-haiku", {"punctuation-05": 'At the desk, I asked, "Where is Gate 4?"'})
    save_run(standard, "claude-sonnet")
    assert main(["score-grammar", str(light), str(standard)]) == 0
    assert json.loads(capsys.readouterr().out)["lightweight"]["missed_ids"] == []
