from enum import StrEnum
from pathlib import Path

import yaml
from pydantic import BaseModel


class Tier(StrEnum):
    LIGHTWEIGHT = "lightweight"
    STANDARD = "standard"
    ADVANCED = "advanced"


class Model(BaseModel):
    id: str
    provider: str
    api_model_id: str | None = None
    tier: Tier
    input_per_mtok: float
    output_per_mtok: float
    context_window: int
    effort_levels: list[str]
    cli_models: dict[str, str] = {}


def load_catalog(path: Path) -> list[Model]:
    data = yaml.safe_load(path.read_text())
    return [Model(**entry) for entry in data["models"]]


_TIER_RANK = {Tier.LIGHTWEIGHT: 0, Tier.STANDARD: 1, Tier.ADVANCED: 2}


def capable_models(models: list[Model], required: Tier) -> list[Model]:
    return [m for m in models if _TIER_RANK[m.tier] >= _TIER_RANK[required]]


_DEFAULT_CATALOG_PATH = Path(__file__).with_name("catalog.yaml")


def default_catalog() -> list[Model]:
    return load_catalog(_DEFAULT_CATALOG_PATH)
