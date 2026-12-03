from tokenwise.cli import build_claude_command


def test_claude_command_passes_model_alias_and_task():
    assert build_claude_command("haiku", "Fix the typo") == [
        "claude",
        "--model",
        "haiku",
        "Fix the typo",
    ]
