from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends, FastAPI
from pydantic import BaseModel, StringConstraints

from tokenwise.anthropic_provider import AnthropicProvider
from tokenwise.catalog import default_catalog
from tokenwise.gateway import Gateway, GatewayResult, Provider
from tokenwise.ml_classifier import default_hybrid
from tokenwise.recommender import Recommendation, recommend

app = FastAPI(title="TokenWise")


class AnalyzeRequest(BaseModel):
    task: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/v1/analyze")
def analyze(request: AnalyzeRequest) -> Recommendation:
    return recommend(request.task, default_catalog(), classifier=default_hybrid().classify)


class CompleteRequest(AnalyzeRequest):
    user: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


def get_provider() -> Iterator[Provider]:
    provider = AnthropicProvider(catalog=default_catalog())
    try:
        yield provider
    finally:
        provider.close()


@app.post("/v1/complete")
def complete(
    payload: CompleteRequest, provider: Annotated[Provider, Depends(get_provider)]
) -> GatewayResult:
    return Gateway(provider, default_catalog()).complete(payload.task, payload.user)
