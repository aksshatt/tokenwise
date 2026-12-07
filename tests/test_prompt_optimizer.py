from tokenwise.prompt_optimizer import optimize_prompt


def test_optimizer_removes_filler_and_duplicate_sentences():
    prompt = (
        "Please update the README and deployment checklist. "
        "Please update the README and deployment checklist. "
        "Keep the changelog intact."
    )

    result = optimize_prompt(prompt)

    assert result.accepted is True
    assert result.optimized == (
        "Update the README and deployment checklist. Keep the changelog intact."
    )
    assert result.requirements == [
        "Update the README and deployment checklist",
        "Keep the changelog intact",
    ]
    assert result.proposed_requirements == result.requirements
    assert result.lost_requirements == []
    assert result.tokens_saved > 0


def test_optimizer_blocks_a_rewrite_that_drops_a_requirement():
    prompt = "Update the README. Do not delete the migration guide."

    result = optimize_prompt(prompt, rewriter=lambda _: "Update the README.")

    assert result.accepted is False
    assert result.proposed == "Update the README."
    assert result.proposed_requirements == ["Update the README"]
    assert result.optimized == prompt
    assert result.lost_requirements == ["Do not delete the migration guide"]
    assert result.tokens_saved == 0
    assert "-Update the README. Do not delete the migration guide." in result.diff
    assert "+Update the README." in result.diff


def test_optimizer_preserves_multiline_prompt_structure():
    prompt = "- Please update the README.\n- Keep the changelog intact."

    result = optimize_prompt(prompt)

    assert result.optimized == prompt
    assert result.tokens_saved == 0
