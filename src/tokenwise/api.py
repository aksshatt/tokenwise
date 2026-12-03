from functools import cache
from typing import Annotated

from fastapi import FastAPI
from pydantic import BaseModel, StringConstraints

from tokenwise.catalog import default_catalog
from tokenwise.ml_classifier import HybridClassifier, MlClassifier, load_examples
from tokenwise.recommender import Recommendation, recommend

app = FastAPI(title="TokenWise")


class AnalyzeRequest(BaseModel):
    task: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


@cache
def _classifier() -> HybridClassifier:
    return HybridClassifier(MlClassifier.train(load_examples()))


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/v1/analyze")
def analyze(request: AnalyzeRequest) -> Recommendation:
    return recommend(request.task, default_catalog(), classifier=_classifier().classify)
