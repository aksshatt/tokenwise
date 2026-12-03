from enum import StrEnum

from pydantic import BaseModel

from tokenwise.catalog import Tier


class Effort(StrEnum):
    MINIMAL = "minimal"
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    MAX = "max"


class Classification(BaseModel):
    category: str
    tier: Tier
    effort: Effort


def classify(task: str) -> Classification:
    return Classification(category="grammar", tier=Tier.LIGHTWEIGHT, effort=Effort.MINIMAL)
