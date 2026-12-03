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
    tier: Tier
    input_per_mtok: float
    output_per_mtok: float
    context_window: int
    effort_levels: list[str]


def load_catalog(path: Path) -> list[Model]:
    data = yaml.safe_load(path.read_text())
    return [Model(**entry) for entry in data["models"]]
