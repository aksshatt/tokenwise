from tokenwise.history_optimizer import review_history


def test_flags_oversized_logs_and_recommends_a_compact_summary():
    review = review_history("ERROR request failed\n" * 2_000)

    assert review.estimated_tokens == 10_500
    assert review.content_kind == "log"
    assert review.oversized is True
    assert "Summarize" in review.suggestion
