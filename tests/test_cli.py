import json

from tokenwise.cli import build_claude_command, main


def test_claude_command_passes_model_alias_and_task():
    assert build_claude_command("haiku", "Fix the typo") == [
        "claude",
        "--model",
        "haiku",
        "Fix the typo",
    ]


def test_analyze_prints_recommendation_json(capsys):
    exit_code = main(["analyze", "Correct the grammar in this paragraph"])

    assert exit_code == 0
    assert json.loads(capsys.readouterr().out)["model_id"] == "claude-haiku"


def test_run_claude_launches_claude_code_with_recommended_alias():
    launched = []

    exit_code = main(
        ["run", "claude", "Correct the grammar in this paragraph"],
        runner=lambda command: launched.append(command) or 0,
    )

    assert exit_code == 0
    assert launched == [build_claude_command("haiku", "Correct the grammar in this paragraph")]
