import json
from importlib.metadata import entry_points

from tokenwise.catalog import Model, Tier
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


def _model(id: str, tier: Tier, price: float, cli_models: dict[str, str]) -> Model:
    return Model(
        id=id,
        provider="acme",
        tier=tier,
        input_per_mtok=price,
        output_per_mtok=price,
        context_window=200_000,
        effort_levels=["minimal", "low", "medium", "high"],
        cli_models=cli_models,
    )


def test_run_only_considers_models_available_in_the_tool():
    catalog = [
        _model("cheap-elsewhere", Tier.LIGHTWEIGHT, 0.1, {}),
        _model("claude-ok", Tier.LIGHTWEIGHT, 1.0, {"claude": "ok"}),
    ]
    launched = []

    main(
        ["run", "claude", "Correct the grammar in this paragraph"],
        runner=lambda command: launched.append(command) or 0,
        catalog=catalog,
    )

    assert launched == [build_claude_command("ok", "Correct the grammar in this paragraph")]


def test_run_prints_plan_with_model_effort_and_cost_before_launch(capsys):
    main(["run", "claude", "Correct the grammar in this paragraph"], runner=lambda _: 0)

    err = capsys.readouterr().err
    assert "model: haiku" in err
    assert "effort: minimal" in err
    assert "estimated cost: $" in err


def test_tokenwise_console_script_points_at_cli_main():
    scripts = entry_points(group="console_scripts")

    assert scripts["tokenwise"].value == "tokenwise.cli:main"


def test_analyze_uses_ml_classifier_for_wording_the_rules_miss(capsys):
    main(["analyze", "Please proofread this paragraph for spelling mistakes"])

    assert json.loads(capsys.readouterr().out)["category"] == "grammar"
