import json

from tokenwise.catalog import Model
from tokenwise.classifier import Effort


def apply_model_allowlist(catalog: list[Model], configured: str | None) -> tuple[list[Model], bool]:
    if configured is None:
        return catalog, False
    allowed = {model_id.strip() for model_id in configured.split(",") if model_id.strip()}
    return [model for model in catalog if model.id in allowed], True


def max_effort_policy(
    category: str | None, configured: str | None, category_config: str | None
) -> Effort | None:
    caps = []
    if configured is not None:
        try:
            caps.append(Effort(configured.strip().lower()))
        except ValueError:
            raise ValueError(
                "TOKENWISE_MAX_EFFORT must be minimal, low, medium, high, or max"
            ) from None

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
            raise ValueError(
                "TOKENWISE_MAX_EFFORT_BY_CATEGORY must be a JSON object of category to effort"
            ) from None
        if category is not None and category in parsed_values:
            caps.append(parsed_values[category])

    return min(caps, key=list(Effort).index) if caps else None
