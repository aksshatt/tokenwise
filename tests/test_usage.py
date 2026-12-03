from tokenwise.usage import UsageEntry, UsageLog


def _entry(user: str = "priya", model_id: str = "claude-haiku", cost: float = 0.01) -> UsageEntry:
    return UsageEntry(
        user=user,
        category="grammar",
        model_id=model_id,
        input_tokens=10,
        output_tokens=5,
        cost_usd=cost,
        cache_hit=False,
        escalations=0,
    )


def test_recorded_entries_are_read_back(tmp_path):
    log = UsageLog(tmp_path / "usage.db")

    log.record(_entry())

    assert log.entries() == [_entry()]
