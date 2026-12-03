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


_RULES: list[tuple[tuple[str, ...], Classification]] = [
    (
        ("grammar",),
        Classification(category="grammar", tier=Tier.LIGHTWEIGHT, effort=Effort.MINIMAL),
    ),
    (
        ("rename",),
        Classification(category="rename", tier=Tier.LIGHTWEIGHT, effort=Effort.MINIMAL),
    ),
    (
        (
            "documentation",
            "docstring",
            "readme",
        ),
        Classification(category="documentation", tier=Tier.STANDARD, effort=Effort.LOW),
    ),
    (
        ("crud",),
        Classification(category="crud_api", tier=Tier.STANDARD, effort=Effort.LOW),
    ),
    (
        (
            "ui bug",
            "css",
            "button",
        ),
        Classification(category="ui_bug", tier=Tier.STANDARD, effort=Effort.LOW),
    ),
    (
        ("debug",),
        Classification(category="complex_debug", tier=Tier.ADVANCED, effort=Effort.HIGH),
    ),
    (
        (
            "entire repository",
            "whole repository",
            "codebase",
        ),
        Classification(category="repo_analysis", tier=Tier.ADVANCED, effort=Effort.HIGH),
    ),
    (
        (
            "architecture",
            "system design",
            "distributed",
        ),
        Classification(category="architecture", tier=Tier.ADVANCED, effort=Effort.HIGH),
    ),
]

_DEFAULT = Classification(category="general", tier=Tier.STANDARD, effort=Effort.MEDIUM)


def classify(task: str) -> Classification:
    text = task.lower()
    for keywords, result in _RULES:
        if any(keyword in text for keyword in keywords):
            return result
    return _DEFAULT
