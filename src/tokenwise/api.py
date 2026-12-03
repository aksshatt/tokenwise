from fastapi import FastAPI
from pydantic import BaseModel

from tokenwise.catalog import default_catalog
from tokenwise.recommender import Recommendation, recommend

app = FastAPI(title="TokenWise")


class AnalyzeRequest(BaseModel):
    task: str


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/v1/analyze")
def analyze(request: AnalyzeRequest) -> Recommendation:
    return recommend(request.task, default_catalog())
