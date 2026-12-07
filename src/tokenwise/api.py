import os
from collections.abc import Iterator
from contextlib import asynccontextmanager, closing
from pathlib import Path
from typing import Annotated

from fastapi import Depends, FastAPI, Request
from pydantic import BaseModel, StringConstraints

from tokenwise.anthropic_provider import AnthropicProvider
from tokenwise.catalog import Model, default_catalog
from tokenwise.gateway import Gateway, GatewayResult, Provider
from tokenwise.ml_classifier import default_hybrid
from tokenwise.prompt_optimizer import PromptOptimization, optimize_prompt
from tokenwise.recommender import Recommendation, recommend
from tokenwise.usage import UsageLog


@asynccontextmanager
async def lifespan(app: FastAPI):
    yield {"completion_cache": {}}


app = FastAPI(title="TokenWise", lifespan=lifespan)


def _anthropic_catalog() -> list[Model]:
    return [model for model in default_catalog() if model.provider == "anthropic"]


class AnalyzeRequest(BaseModel):
    task: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class OptimizeRequest(BaseModel):
    prompt: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/v1/optimize")
def optimize(request: OptimizeRequest) -> PromptOptimization:
    return optimize_prompt(request.prompt)


@app.post("/v1/analyze")
def analyze(request: AnalyzeRequest) -> Recommendation:
    return recommend(request.task, _anthropic_catalog(), classifier=default_hybrid().classify)


class CompleteRequest(AnalyzeRequest):
    user: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


def get_provider() -> Iterator[Provider]:
    provider = AnthropicProvider(catalog=_anthropic_catalog())
    try:
        yield provider
    finally:
        provider.close()


@app.post("/v1/complete")
def complete(
    payload: CompleteRequest, request: Request, provider: Annotated[Provider, Depends(get_provider)]
) -> GatewayResult:
    with closing(open_usage_log()) as usage_log:
        gateway = Gateway(
            provider,
            _anthropic_catalog(),
            usage_log=usage_log,
            cache=request.state.completion_cache,
        )
        return gateway.complete(payload.task, payload.user)


def open_usage_log() -> UsageLog:
    return UsageLog(Path(os.environ.get("TOKENWISE_USAGE_DB", "tokenwise-usage.db")))


@app.get("/v1/usage/by-user")
def usage_by_user() -> dict[str, float]:
    with closing(open_usage_log()) as log:
        return log.spend_by_user()


@app.get("/v1/usage/by-model")
def usage_by_model() -> dict[str, float]:
    with closing(open_usage_log()) as log:
        return log.spend_by_model()


@app.get("/v1/usage/savings")
def usage_savings() -> dict[str, float | int]:
    with closing(open_usage_log()) as log:
        return log.savings()
