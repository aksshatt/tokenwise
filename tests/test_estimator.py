from tokenwise.estimator import estimate_input_tokens


def test_input_tokens_are_about_four_characters_each_rounded_up():
    assert estimate_input_tokens("a" * 9) == 3
