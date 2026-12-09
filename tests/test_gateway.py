from tokenwise.catalog import default_catalog
from tokenwise.classifier import Effort
from tokenwise.estimator import Estimate, estimate_cost
from tokenwise.gateway import Completion, Gateway
from tokenwise.usage import UsageEntry, UsageLog


class FakeProvider:
    def __init__(self, reply: str = "done") -> None:
        self.reply = reply
        self.calls: list[str] = []

    def complete(self, model_id: str, prompt: str, effort: str | None = None) -> Completion:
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


def test_identical_tasks_from_different_users_do_not_share_cached_answers():
    provider = FakeProvider()
    gateway = Gateway(provider, default_catalog())
    task = "Correct the grammar in this paragraph"

    first = gateway.complete(task, user="priya")
    second = gateway.complete(task, user="rohan")

    assert provider.calls == ["claude-haiku", "claude-haiku"]
    assert first.cache_hit is False
    assert second.cache_hit is False


def test_category_feedback_can_outweigh_small_price_difference(tmp_path):
    cheap = default_catalog()[0].model_copy(
        update={"id": "cheap", "input_per_mtok": 1.0, "output_per_mtok": 5.0}
    )
    reliable = cheap.model_copy(
        update={"id": "reliable", "input_per_mtok": 2.0, "output_per_mtok": 10.0}
    )
    log = UsageLog(tmp_path / "usage.db")
    for index in range(5):
        log.record_feedback(
            user=f"user-{index}", model_id="cheap", category="grammar", helpful=False, retried=True
        )
        log.record_feedback(
            user=f"user-{index}",
            model_id="reliable",
            category="grammar",
            helpful=True,
            retried=False,
        )

    result = Gateway(FakeProvider(), [cheap, reliable], usage_log=log).complete(
        "Correct the grammar in this paragraph"
    )

    assert result.model_id == "reliable"


def test_effort_policy_skips_escalation_models_above_the_cap():
    lightweight = default_catalog()[0]
    standard = default_catalog()[1].model_copy(update={"effort_levels": ["high"]})
    provider = FakeProvider()
    gateway = Gateway(
        provider,
        [lightweight, standard],
        validator=lambda task, text: False,
        max_effort=Effort.LOW,
    )

    result = gateway.complete("Correct the grammar in this paragraph")

    assert result.attempts == [lightweight.id]
    assert provider.calls == [lightweight.id]


def test_gateway_can_restrict_candidates_to_a_provider():
    provider = FakeProvider()

    result = Gateway(provider, default_catalog(), provider_name="openai").complete(
        "Correct the grammar in this paragraph"
    )

    assert result.model_id == "gpt-6-luna"
    assert provider.calls == ["gpt-6-luna"]


def test_gateway_passes_the_recommended_effort_to_the_provider():
    class EffortProvider:
        def __init__(self):
            self.efforts = []

        def complete(self, model_id, prompt, effort=None):
            self.efforts.append(effort)
            return Completion(text="done", input_tokens=10, output_tokens=5)

    provider = EffortProvider()
    gateway = Gateway(provider, default_catalog(), provider_name="openai")

    gateway.complete("Correct the grammar in this paragraph")

    assert provider.efforts == ["low"]


def test_gateway_raises_tier_when_classifier_confidence_is_low():
    class ConfidenceClassifier:
        def __call__(self, task):
            from tokenwise.classifier import profile

            return profile("documentation"), 0.6

    result = Gateway(FakeProvider(), default_catalog(), classifier=ConfidenceClassifier()).complete(
        "Generate documentation"
    )

    assert result.model_id == "claude-opus"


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
    small, _, big = [model for model in default_catalog() if model.provider == "anthropic"]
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


def test_records_usage_summed_across_escalation_attempts(tmp_path):
    log = UsageLog(tmp_path / "usage.db")
    gateway = Gateway(
        FakeProvider(),
        default_catalog(),
        validator=lambda task, text: "claude-sonnet" in text,
        usage_log=log,
    )

    gateway.complete("Correct the grammar in this paragraph", user="priya")

    haiku, sonnet = default_catalog()[0], default_catalog()[1]
    one_call = Estimate(input_tokens=10, output_tokens=5, reasoning_tokens=0)
    assert log.entries() == [
        UsageEntry(
            user="priya",
            category="grammar",
            model_id="claude-sonnet",
            input_tokens=20,
            output_tokens=10,
            cost_usd=estimate_cost(haiku, one_call) + estimate_cost(sonnet, one_call),
            cache_hit=False,
            escalations=1,
        )
    ]


def test_cache_hits_are_recorded_at_zero_cost(tmp_path):
    log = UsageLog(tmp_path / "usage.db")
    gateway = Gateway(FakeProvider(), default_catalog(), usage_log=log)
    task = "Correct the grammar in this paragraph"

    gateway.complete(task, user="priya")
    gateway.complete(task, user="priya")

    cached = log.entries()[-1]
    assert cached.cache_hit is True
    assert cached.cost_usd == 0
    assert cached.input_tokens == 0
