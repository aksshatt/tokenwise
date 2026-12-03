from tokenwise.catalog import default_catalog
from tokenwise.gateway import Completion, Gateway


class FakeProvider:
    def __init__(self, reply: str = "done") -> None:
        self.reply = reply
        self.calls: list[str] = []

    def complete(self, model_id: str, prompt: str) -> Completion:
        self.calls.append(model_id)
        return Completion(text=f"{self.reply} by {model_id}", input_tokens=10, output_tokens=5)


def test_completes_task_on_the_recommended_model():
    provider = FakeProvider()

    result = Gateway(provider, default_catalog()).complete("Correct the grammar in this paragraph")

    assert result.text == "done by claude-haiku"
    assert result.model_id == "claude-haiku"


def test_repeated_task_is_served_from_cache_without_calling_provider():
    provider = FakeProvider()
    gateway = Gateway(provider, default_catalog())
    task = "Correct the grammar in this paragraph"

    first = gateway.complete(task)
    second = gateway.complete(task)

    assert provider.calls == ["claude-haiku"]
    assert second.text == first.text
    assert second.cache_hit is True
    assert first.cache_hit is False


def test_escalates_to_next_tier_when_validation_fails():
    provider = FakeProvider()
    gateway = Gateway(
        provider,
        default_catalog(),
        validator=lambda task, text: "claude-haiku" not in text,
    )

    result = gateway.complete("Correct the grammar in this paragraph")

    assert provider.calls == ["claude-haiku", "claude-sonnet"]
    assert result.model_id == "claude-sonnet"
    assert result.attempts == ["claude-haiku", "claude-sonnet"]
    assert result.validated is True


def test_escalation_attempts_each_available_stronger_tier_only_once():
    small, _, big = default_catalog()
    provider = FakeProvider()
    gateway = Gateway(provider, [small, big], validator=lambda task, text: False)
    assert gateway.complete("Correct the grammar").attempts == [small.id, big.id]


def test_keeps_escalating_until_validation_passes():
    provider = FakeProvider()
    gateway = Gateway(
        provider, default_catalog(), validator=lambda task, text: "claude-opus" in text
    )

    result = gateway.complete("Correct the grammar in this paragraph")

    assert result.attempts == ["claude-haiku", "claude-sonnet", "claude-opus"]
    assert result.validated is True


def test_stops_at_the_top_tier_and_reports_unvalidated_result():
    provider = FakeProvider()
    gateway = Gateway(provider, default_catalog(), validator=lambda task, text: False)

    result = gateway.complete("Correct the grammar in this paragraph")

    assert result.attempts == ["claude-haiku", "claude-sonnet", "claude-opus"]
    assert result.validated is False


def test_respects_max_escalations():
    provider = FakeProvider()
    gateway = Gateway(
        provider, default_catalog(), validator=lambda task, text: False, max_escalations=1
    )

    result = gateway.complete("Correct the grammar in this paragraph")

    assert result.attempts == ["claude-haiku", "claude-sonnet"]


def test_unvalidated_results_are_not_cached():
    provider = FakeProvider()
    gateway = Gateway(provider, default_catalog(), validator=lambda task, text: False)
    task = "Correct the grammar in this paragraph"

    gateway.complete(task)
    second = gateway.complete(task)

    assert second.cache_hit is False
