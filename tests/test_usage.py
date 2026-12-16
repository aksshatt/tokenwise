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


def test_spend_by_user_sums_cost_per_user(tmp_path):
    log = UsageLog(tmp_path / "usage.db")
    log.record(_entry(user="priya", cost=0.25))
    log.record(_entry(user="priya", cost=0.5))
    log.record(_entry(user="rohan", cost=1.0))

    assert log.spend_by_user() == {"priya": 0.75, "rohan": 1.0}


def test_spend_by_model_sums_cost_per_model(tmp_path):
    log = UsageLog(tmp_path / "usage.db")
    log.record(_entry(model_id="claude-haiku", cost=0.25))
    log.record(_entry(model_id="claude-opus", cost=2.0))
    log.record(_entry(model_id="claude-opus", cost=1.0))

    assert log.spend_by_model() == {"claude-haiku": 0.25, "claude-opus": 3.0}


def test_new_usage_rows_have_a_utc_timestamp_for_monthly_budgets(tmp_path):
    import sqlite3
    from datetime import UTC, datetime

    path = tmp_path / "usage.db"
    log = UsageLog(path)
    log.record(_entry())
    log.close()
    with sqlite3.connect(path) as db:
        row = db.execute("SELECT recorded_at FROM usage_time WHERE usage_id=1").fetchone()
    assert row[0][:10] == datetime.now(UTC).date().isoformat()


def test_feedback_success_rates_require_five_responses_and_are_category_scoped(tmp_path):
    log = UsageLog(tmp_path / "usage.db")
    for index in range(4):
        log.record_feedback(
            user=f"user-{index}",
            model_id="claude-haiku",
            category="grammar",
            helpful=True,
            retried=False,
        )

    assert log.feedback_success_rates("grammar") == {}

    log.record_feedback(
        user="user-4",
        model_id="claude-haiku",
        category="grammar",
        helpful=False,
        retried=True,
    )
    log.record_feedback(
        user="user-5",
        model_id="claude-haiku",
        category="documentation",
        helpful=False,
        retried=True,
    )

    assert log.feedback_success_rates("grammar") == {"claude-haiku": 5 / 7}
