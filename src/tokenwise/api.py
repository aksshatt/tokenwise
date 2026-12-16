import json
import os
from collections.abc import Iterator
from contextlib import asynccontextmanager, closing
from pathlib import Path
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, StringConstraints

from tokenwise.anthropic_provider import AnthropicProvider
from tokenwise.catalog import Model, default_catalog
from tokenwise.classifier import Effort
from tokenwise.context_optimizer import ContextFile, ContextSuggestion, select_files
from tokenwise.gateway import Gateway, GatewayResult, Provider
from tokenwise.history_optimizer import HistoryReview, review_history
from tokenwise.ml_classifier import default_hybrid
from tokenwise.openai_provider import OpenAIProvider
from tokenwise.prompt_optimizer import PromptOptimization, optimize_prompt
from tokenwise.provider_router import ProviderRouter
from tokenwise.recommender import (
    NoCapableModelError,
    NoContextWindowModelError,
    Recommendation,
    recommend,
)
from tokenwise.usage import UsageLog
from tokenwise.validators import validate_output


@asynccontextmanager
async def lifespan(app: FastAPI):
    yield {"completion_cache": {}}


app = FastAPI(title="TokenWise", lifespan=lifespan)


@app.exception_handler(NoContextWindowModelError)
async def context_window_error_handler(
    request: Request, error: NoContextWindowModelError
) -> JSONResponse:
    return JSONResponse(status_code=422, content={"detail": str(error)})


@app.exception_handler(NoCapableModelError)
async def capability_error_handler(request: Request, error: NoCapableModelError) -> JSONResponse:
    return JSONResponse(status_code=422, content={"detail": str(error)})


def _anthropic_catalog() -> list[Model]:
    return [model for model in default_catalog() if model.provider == "anthropic"]


def _available_catalog() -> list[Model]:
    configured = {
        provider
        for provider, variable in (
            ("anthropic", "ANTHROPIC_API_KEY"),
            ("openai", "OPENAI_API_KEY"),
        )
        if os.environ.get(variable)
    }
    if not configured:
        configured = {"anthropic"}
    return [model for model in default_catalog() if model.provider in configured]


def _apply_model_allowlist(catalog: list[Model]) -> tuple[list[Model], bool]:
    configured = os.environ.get("TOKENWISE_ALLOWED_MODELS")
    if configured is None:
        return catalog, False
    allowed = {model_id.strip() for model_id in configured.split(",") if model_id.strip()}
    return [model for model in catalog if model.id in allowed], True


def _max_effort_policy(category: str | None = None) -> Effort | None:
    caps = []
    configured = os.environ.get("TOKENWISE_MAX_EFFORT")
    if configured is not None:
        try:
            caps.append(Effort(configured.strip().lower()))
        except ValueError:
            raise HTTPException(
                status_code=500,
                detail="TOKENWISE_MAX_EFFORT must be minimal, low, medium, high, or max",
            ) from None

    category_config = os.environ.get("TOKENWISE_MAX_EFFORT_BY_CATEGORY")
    if category_config is not None:
        try:
            values = json.loads(category_config)
            if not isinstance(values, dict):
                raise ValueError
            parsed_values = {
                key: Effort(value.strip().lower())
                for key, value in values.items()
                if isinstance(key, str) and isinstance(value, str)
            }
            if len(parsed_values) != len(values):
                raise ValueError
        except (json.JSONDecodeError, AttributeError, ValueError):
            raise HTTPException(
                status_code=500,
                detail=(
                    "TOKENWISE_MAX_EFFORT_BY_CATEGORY must be a JSON object of category to effort"
                ),
            ) from None
        if category is not None and category in parsed_values:
            caps.append(parsed_values[category])

    return min(caps, key=list(Effort).index) if caps else None


class AnalyzeRequest(BaseModel):
    task: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class OptimizeRequest(BaseModel):
    prompt: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class ContextRequest(BaseModel):
    task: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
    files: list[ContextFile]
    token_budget: int = Field(default=4_000, ge=0)


class HistoryRequest(BaseModel):
    history: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
    token_budget: int = Field(default=8_000, ge=1)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/v1/optimize")
def optimize(request: OptimizeRequest) -> PromptOptimization:
    return optimize_prompt(request.prompt)


@app.post("/v1/context")
def context(request: ContextRequest) -> ContextSuggestion:
    return select_files(request.task, request.files, request.token_budget)


@app.post("/v1/history/review")
def history_review(request: HistoryRequest) -> HistoryReview:
    return review_history(request.history, request.token_budget)


@app.post("/v1/analyze")
def analyze(request: AnalyzeRequest) -> Recommendation:
    classification, confidence = default_hybrid().classify_with_confidence(request.task)
    catalog, policy_active = _apply_model_allowlist(_available_catalog())
    try:
        return recommend(
            request.task,
            catalog,
            classifier=lambda task: classification,
            confidence=confidence,
            max_effort=_max_effort_policy(classification.category),
        )
    except (NoCapableModelError, NoContextWindowModelError):
        if policy_active:
            raise HTTPException(
                status_code=403, detail="No allowed model meets this task's requirements"
            ) from None
        raise


class CompleteRequest(AnalyzeRequest):
    user: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
    cache: bool = False


class FeedbackRequest(BaseModel):
    user: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
    model_id: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
    category: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
    helpful: bool
    retried: bool


def get_provider() -> Iterator[Provider]:
    catalog, policy_active = _apply_model_allowlist(_available_catalog())
    if policy_active and not catalog:
        raise HTTPException(status_code=403, detail="The model allowlist disables all models")
    providers: dict[str, Provider] = {}
    if any(model.provider == "anthropic" for model in catalog) and os.environ.get(
        "ANTHROPIC_API_KEY"
    ):
        providers["anthropic"] = AnthropicProvider(
            catalog=[model for model in catalog if model.provider == "anthropic"]
        )
    if any(model.provider == "openai" for model in catalog) and os.environ.get("OPENAI_API_KEY"):
        providers["openai"] = OpenAIProvider(
            catalog=[model for model in catalog if model.provider == "openai"]
        )
    if not providers:
        raise HTTPException(
            status_code=503,
            detail="Set ANTHROPIC_API_KEY or OPENAI_API_KEY",
        )
    provider = ProviderRouter(providers, catalog)
    try:
        yield provider
    finally:
        for configured_provider in providers.values():
            configured_provider.close()


@app.post("/v1/complete")
def complete(
    payload: CompleteRequest, request: Request, provider: Annotated[Provider, Depends(get_provider)]
) -> GatewayResult:
    catalog, policy_active = _apply_model_allowlist(_available_catalog())
    classifier = default_hybrid().classify_with_confidence
    classification, _ = classifier(payload.task)
    with closing(open_usage_log()) as usage_log:
        gateway = Gateway(
            provider,
            catalog,
            validator=validate_output,
            usage_log=usage_log,
            cache=request.state.completion_cache if payload.cache else None,
            provider_name=None,
            classifier=classifier,
            max_effort=_max_effort_policy(classification.category),
        )
        try:
            return gateway.complete(payload.task, payload.user)
        except (NoCapableModelError, NoContextWindowModelError):
            if policy_active:
                raise HTTPException(
                    status_code=403, detail="No allowed model meets this task's requirements"
                ) from None
            raise


@app.post("/v1/feedback", status_code=201)
def feedback(payload: FeedbackRequest) -> dict[str, bool]:
    with closing(open_usage_log()) as usage_log:
        usage_log.record_feedback(
            user=payload.user,
            model_id=payload.model_id,
            category=payload.category,
            helpful=payload.helpful,
            retried=payload.retried,
        )
    return {"recorded": True}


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
