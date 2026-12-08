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
    complexity: int = 3


_CATEGORY_COMPLEXITY = {
    "grammar": 1,
    "rename": 1,
    "documentation": 2,
    "crud_api": 3,
    "ui_bug": 3,
    "complex_debug": 4,
    "repo_analysis": 5,
    "architecture": 5,
    "general": 3,
}


def _rule(
    category: str, tier: Tier, effort: Effort, *keywords: str
) -> tuple[tuple[str, ...], Classification]:
    return keywords, Classification(
        category=category,
        tier=tier,
        effort=effort,
        complexity=_CATEGORY_COMPLEXITY[category],
    )


# First match wins. Known v1 limitation: a task matching several rules (e.g. "rename
# across the whole codebase") takes the first. The ML classifier replaces this.
_RULES = [
    _rule("grammar", Tier.LIGHTWEIGHT, Effort.MINIMAL, "grammar"),
    _rule("rename", Tier.LIGHTWEIGHT, Effort.MINIMAL, "rename"),
    _rule("documentation", Tier.STANDARD, Effort.LOW, "documentation", "docstring", "readme"),
    _rule("crud_api", Tier.STANDARD, Effort.LOW, "crud"),
    _rule("ui_bug", Tier.STANDARD, Effort.LOW, "ui bug", "css", "button"),
    _rule("complex_debug", Tier.ADVANCED, Effort.HIGH, "debug"),
    _rule(
        "repo_analysis",
        Tier.ADVANCED,
        Effort.HIGH,
        "entire repository",
        "whole repository",
        "codebase",
    ),
    _rule(
        "architecture", Tier.ADVANCED, Effort.HIGH, "architecture", "system design", "distributed"
    ),
]

_DEFAULT = Classification(category="general", tier=Tier.STANDARD, effort=Effort.MEDIUM)


def classify(task: str) -> Classification:
    text = task.lower()
    for keywords, result in _RULES:
        if any(keyword in text for keyword in keywords):
            return result
    return _DEFAULT


_PROFILES = {result.category: result for _, result in _RULES} | {_DEFAULT.category: _DEFAULT}


def profile(category: str) -> Classification:
    return _PROFILES[category]
