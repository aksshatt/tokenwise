from tokenwise.catalog import Model
from tokenwise.gateway import Completion, Provider


class ProviderRouter:
    """Dispatch completions to the provider that owns each catalog model."""

    def __init__(self, providers: dict[str, Provider], catalog: list[Model]) -> None:
        self._providers = providers
        self._models = {model.id: model for model in catalog}

    def complete(self, model_id: str, prompt: str, effort: str | None = None) -> Completion:
        model = self._models[model_id]
        try:
            provider = self._providers[model.provider]
        except KeyError as exc:
            raise ValueError(f"No provider configured for {model.provider!r}") from exc
        return provider.complete(model_id, prompt, effort)
