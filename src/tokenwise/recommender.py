from pydantic import BaseModel

from tokenwise.catalog import Model, capable_models
from tokenwise.classifier import classify


class Recommendation(BaseModel):
    model_id: str


def recommend(task: str, catalog: list[Model]) -> Recommendation:
    classification = classify(task)
    candidates = capable_models(catalog, classification.tier)
    cheapest = min(candidates, key=lambda m: m.input_per_mtok + m.output_per_mtok)
    return Recommendation(model_id=cheapest.id)
