import json
from contextlib import closing
from importlib.metadata import entry_points
from types import SimpleNamespace

from tokenwise.catalog import Model, Tier
from tokenwise.classifier import profile
from tokenwise.cli import build_claude_command, build_codex_command, main
from tokenwise.usage import UsageLog


def test_claude_command_passes_model_alias_and_task():
    assert build_claude_command("haiku", "Fix the typo") == [
        "claude",
        "--model",
        "haiku",
        "Fix the typo",
    ]


def test_codex_command_passes_model_effort_and_task():
    assert build_codex_command("gpt-6-luna", "low", "Fix the typo") == [
        "codex",
        "exec",
        "--model",
        "gpt-6-luna",
        "-c",
        'model_reasoning_effort="low"',
        "Fix the typo",
    ]


def test_analyze_prints_recommendation_json(capsys):
    exit_code = main(["analyze", "Correct the grammar in this paragraph"])

    assert exit_code == 0
    assert json.loads(capsys.readouterr().out)["model_id"] == "claude-haiku"


def test_cli_analyze_surfaces_confidence_and_raises_tier_when_low(monkeypatch, capsys):
    monkeypatch.setattr(
        "tokenwise.cli.default_hybrid",
        lambda: SimpleNamespace(
            classify_with_confidence=lambda task: (profile("documentation"), 0.6)
        ),
    )

    assert main(["analyze", "Generate documentation"]) == 0

    response = json.loads(capsys.readouterr().out)
    assert response["confidence"] == 0.6
    assert response["tier"] == "advanced"
    assert response["model_id"] == "claude-opus"


def test_analyze_can_recommend_a_codex_model(capsys):
    exit_code = main(["analyze", "--tool", "codex", "Correct the grammar in this paragraph"])

    assert exit_code == 0
    assert json.loads(capsys.readouterr().out)["model_id"] == "gpt-6-luna"


def test_optimize_prompt_prints_a_diff_and_token_savings(capsys):
    prompt = "Please update the README. Please update the README."

    exit_code = main(["optimize-prompt", prompt])

    assert exit_code == 0
    result = json.loads(capsys.readouterr().out)
    assert result["original"] == prompt
    assert result["optimized"] == "Update the README."
    assert result["accepted"] is True
    assert result["tokens_saved"] > 0
    assert "-Please update the README. Please update the README." in result["diff"]
    assert "+Update the README." in result["diff"]


def test_run_claude_launches_claude_code_with_recommended_alias():
    launched = []

    exit_code = main(
        ["run", "claude", "Correct the grammar in this paragraph"],
        runner=lambda command: launched.append(command) or 0,
    )

    assert exit_code == 0
    assert launched == [
        build_claude_command("haiku", "Correct the grammar in this paragraph", "minimal")
    ]


def test_run_codex_launches_recommended_model_and_effort():
    launched = []
    catalog = [
        Model(
            id="gpt-6-luna",
            provider="openai",
            tier=Tier.LIGHTWEIGHT,
            input_per_mtok=1.0,
            output_per_mtok=1.0,
            context_window=1_000_000,
            effort_levels=["low", "medium", "high"],
            cli_models={"codex": "gpt-6-luna"},
        )
    ]

    exit_code = main(
        ["run", "codex", "Correct the grammar in this paragraph"],
        runner=lambda command: launched.append(command) or 0,
        catalog=catalog,
    )

    assert exit_code == 0
    assert launched == [
        build_codex_command("gpt-6-luna", "low", "Correct the grammar in this paragraph")
    ]


def test_run_codex_reports_when_no_model_meets_the_task_tier(capsys):
    launched = []

    exit_code = main(
        ["run", "codex", "Design the architecture for this whole codebase"],
        runner=lambda command: launched.append(command) or 0,
    )

    assert exit_code == 2
    assert launched == []
    assert "No model in the catalog meets the advanced tier" in capsys.readouterr().err


def test_run_reports_when_allowed_model_context_is_too_small(capsys):
    launched = []
    catalog = [
        Model(
            id="tiny-claude",
            provider="anthropic",
            tier=Tier.LIGHTWEIGHT,
            input_per_mtok=1.0,
            output_per_mtok=1.0,
            context_window=1,
            effort_levels=["minimal", "low"],
            cli_models={"claude": "tiny"},
        )
    ]

    assert (
        main(
            ["run", "claude", "Correct the grammar in this paragraph"],
            runner=lambda command: launched.append(command) or 0,
            catalog=catalog,
        )
        == 2
    )

    assert launched == []
    assert "can fit the estimated input" in capsys.readouterr().err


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

    assert launched == [
        build_claude_command("ok", "Correct the grammar in this paragraph", "minimal")
    ]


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


def test_analyze_respects_model_allowlist(monkeypatch, capsys):
    monkeypatch.setenv("TOKENWISE_ALLOWED_MODELS", "claude-sonnet")

    assert main(["analyze", "Correct the grammar in this paragraph"]) == 0

    assert json.loads(capsys.readouterr().out)["model_id"] == "claude-sonnet"


def test_run_does_not_launch_model_blocked_by_allowlist(monkeypatch, capsys):
    monkeypatch.setenv("TOKENWISE_ALLOWED_MODELS", "claude-sonnet")
    launched = []

    assert (
        main(
            ["run", "claude", "Correct the grammar in this paragraph"],
            runner=lambda command: launched.append(command) or 0,
        )
        == 0
    )

    assert launched == [
        [
            "claude",
            "--model",
            "sonnet",
            "--effort",
            "low",
            "Correct the grammar in this paragraph",
        ]
    ]


def test_analyze_and_run_apply_effort_caps(monkeypatch, capsys):
    monkeypatch.setenv("TOKENWISE_MAX_EFFORT", "low")
    assert main(["analyze", "Design the architecture for this whole codebase"]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["effort"] == "low"

    monkeypatch.setattr(
        "tokenwise.cli.default_hybrid",
        lambda: SimpleNamespace(classify_with_confidence=lambda task: (profile("general"), 1.0)),
    )
    launched = []
    assert (
        main(
            ["run", "codex", "Handle this request"],
            runner=lambda command: launched.append(command) or 0,
        )
        == 0
    )
    assert 'model_reasoning_effort="low"' in launched[0]


def test_run_passes_category_effort_cap_to_claude(monkeypatch):
    monkeypatch.setenv("TOKENWISE_MAX_EFFORT_BY_CATEGORY", '{"general":"medium"}')
    monkeypatch.setattr(
        "tokenwise.cli.default_hybrid",
        lambda: SimpleNamespace(classify_with_confidence=lambda task: (profile("general"), 1.0)),
    )
    launched = []

    assert (
        main(
            ["run", "claude", "Handle this request"],
            runner=lambda command: launched.append(command) or 0,
        )
        == 0
    )

    assert "--effort" in launched[0]
    assert launched[0][launched[0].index("--effort") + 1] == "medium"


def test_run_uses_category_feedback_from_existing_usage_database(monkeypatch, tmp_path):
    usage_path = tmp_path / "usage.db"
    monkeypatch.setenv("TOKENWISE_USAGE_DB", str(usage_path))
    monkeypatch.setattr(
        "tokenwise.cli.default_hybrid",
        lambda: SimpleNamespace(
            classify_with_confidence=lambda task: (profile("documentation"), 1.0)
        ),
    )
    with closing(UsageLog(usage_path)) as log:
        for _ in range(5):
            log.record_feedback(
                user="priya",
                model_id="sonnet",
                category="documentation",
                helpful=False,
                retried=True,
            )
            log.record_feedback(
                user="rohan",
                model_id="opus",
                category="documentation",
                helpful=True,
                retried=False,
            )
    catalog = [
        Model(
            id="sonnet",
            provider="anthropic",
            tier=Tier.STANDARD,
            input_per_mtok=3.0,
            output_per_mtok=15.0,
            context_window=200_000,
            effort_levels=["minimal", "low", "medium", "high"],
            cli_models={"claude": "sonnet"},
        ),
        Model(
            id="opus",
            provider="anthropic",
            tier=Tier.ADVANCED,
            input_per_mtok=15.0,
            output_per_mtok=75.0,
            context_window=200_000,
            effort_levels=["low", "medium", "high", "max"],
            cli_models={"claude": "opus"},
        ),
    ]
    launched = []

    assert (
        main(
            ["run", "claude", "Generate documentation for this module"],
            runner=lambda command: launched.append(command) or 0,
            catalog=catalog,
        )
        == 0
    )

    assert launched[0][2] == "opus"


def test_cli_reports_invalid_effort_policy(monkeypatch, capsys):
    monkeypatch.setenv("TOKENWISE_MAX_EFFORT", "turbo")

    assert main(["analyze", "Fix typo"]) == 2
    assert "TOKENWISE_MAX_EFFORT" in capsys.readouterr().err
