from pathlib import Path
from typing import Annotated

import yaml
from pydantic import BaseModel, Field

from tokenwise.catalog import Model, Tier
from tokenwise.estimator import Estimate, estimate_cost

KEY = Path(__file__).with_name("data") / "grammar_eval.yaml"
Tokens = Annotated[int, Field(strict=True, ge=0)]


class Answer(BaseModel):
    id: str
    answer: str
    input_tokens: Tokens
    output_tokens: Tokens


class Run(BaseModel):
    model_id: str
    responses: list[Answer]


class Score(BaseModel):
    model_id: str
    cases: int
    correct: int
    correct_by_category: dict[str, int]
    missed_ids: list[str]
    input_tokens: int
    output_tokens: int
    estimated_cost_usd: float


def normalized(text: str) -> str:
    quotes = str.maketrans({"\u2019": "'", "\u2018": "'", "“": '"', "”": '"'})
    return " ".join(text.translate(quotes).split())


def score(path: Path, tier: Tier, catalog: list[Model], cases: list[dict]) -> Score:
    run = Run.model_validate_json(path.read_bytes())
    model = next((m for m in catalog if m.id == run.model_id and m.tier == tier), None)
    if model is None:
        raise ValueError(f"{path}: expected a catalog model in tier {tier}")
    answers = {a.id: a for a in run.responses}
    if len(answers) != len(run.responses) or set(answers) != {c["id"] for c in cases}:
        raise ValueError(f"{path}: expected exactly one response per case in the answer key")
    missed = []
    by_category = {}
    for case in cases:
        answer = answers[case["id"]]
        ok = normalized(answer.answer) in {normalized(a) for a in case["accepted"]}
        category = case["category"]
        by_category[category] = by_category.get(category, 0) + int(ok)
        if not ok:
            missed.append(answer.id)
    usage = Estimate(
        input_tokens=sum(a.input_tokens for a in run.responses),
        output_tokens=sum(a.output_tokens for a in run.responses),
        reasoning_tokens=0,
    )
    return Score(
        model_id=model.id,
        cases=len(cases),
        correct=len(cases) - len(missed),
        correct_by_category=by_category,
        missed_ids=missed,
        input_tokens=usage.input_tokens,
        output_tokens=usage.output_tokens,
        estimated_cost_usd=estimate_cost(model, usage),
    )


def compare(lightweight: Path, standard: Path, catalog: list[Model]) -> dict:
    cases = yaml.safe_load(KEY.read_text())
    light = score(lightweight, Tier.LIGHTWEIGHT, catalog, cases)
    reference = score(standard, Tier.STANDARD, catalog, cases)
    ratio = light.correct / reference.correct if reference.correct else None
    return {
        "lightweight": light.model_dump(),
        "standard": reference.model_dump(),
        "relative_score": ratio,
        "meets_target": ratio is not None
        and ratio >= 0.95
        and light.estimated_cost_usd < reference.estimated_cost_usd,
    }
