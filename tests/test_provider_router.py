from tokenwise.catalog import default_catalog
from tokenwise.gateway import Completion
from tokenwise.provider_router import ProviderRouter


def test_router_dispatches_to_model_provider_and_passes_effort():
    model = next(model for model in default_catalog() if model.provider == "openai")

    class FakeProvider:
        def __init__(self):
            self.calls = []

        def complete(self, model_id, prompt, effort=None):
            self.calls.append((model_id, prompt, effort))
            return Completion(text="answer", input_tokens=1, output_tokens=1)

    provider = FakeProvider()
    router = ProviderRouter({"openai": provider}, [model])

    result = router.complete(model.id, "task", "low")

    assert result.text == "answer"
    assert provider.calls == [(model.id, "task", "low")]
