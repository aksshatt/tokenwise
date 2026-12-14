import argparse
import json
import os
import subprocess
import sys
from collections.abc import Callable
from contextlib import closing
from pathlib import Path

from tokenwise.anthropic_provider import AnthropicProvider
from tokenwise.benchmark import DATASET, benchmark
from tokenwise.catalog import Model, default_catalog
from tokenwise.grammar_eval import compare
from tokenwise.ml_classifier import default_hybrid
from tokenwise.policy import apply_model_allowlist, max_effort_policy
from tokenwise.prompt_optimizer import optimize_prompt
from tokenwise.recommender import NoCapableModelError, NoContextWindowModelError, recommend
from tokenwise.usage import UsageLog


def build_claude_command(model_alias: str, task: str, effort: str | None = None) -> list[str]:
    command = ["claude", "--model", model_alias]
    if effort is not None:
        # Claude Code's CLI starts at low effort; TokenWise's minimal maps to that floor.
        command.extend(["--effort", "low" if effort == "minimal" else effort])
    return [*command, task]


def build_codex_command(model_id: str, effort: str, task: str) -> list[str]:
    return [
        "codex",
        "exec",
        "--model",
        model_id,
        "-c",
        f'model_reasoning_effort="{effort}"',
        task,
    ]


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="tokenwise")
    commands = parser.add_subparsers(dest="command", required=True)
    grammar = commands.add_parser("score-grammar", help="Compare two saved grammar runs offline")
    grammar.add_argument("lightweight", type=Path)
    grammar.add_argument("standard", type=Path)
    optimize = commands.add_parser("optimize-prompt", help="Preview a conservative prompt rewrite")
    optimize.add_argument("prompt")
    bench = commands.add_parser("benchmark", help="Compare routing costs on labelled tasks")
    bench.add_argument("--live", action="store_true", help="Score two paid completions per task")
    bench.add_argument("--dataset", type=Path, default=DATASET)
    analyze = commands.add_parser("analyze", help="Recommend model and effort for a task")
    analyze.add_argument("--tool", choices=["claude", "codex"], default="claude")
    analyze.add_argument("task")
    run = commands.add_parser("run", help="Launch an AI tool with the recommended model")
    run.add_argument("tool", choices=["claude", "codex"])
    run.add_argument("task")
    return parser


def _run_subprocess(command: list[str]) -> int:
    return subprocess.run(command, check=False).returncode


def main(
    argv: list[str] | None = None,
    runner: Callable[[list[str]], int] = _run_subprocess,
    catalog: list[Model] | None = None,
) -> int:
    args = _parser().parse_args(argv)
    catalog = default_catalog() if catalog is None else catalog
    if args.command == "score-grammar":
        try:
            report = compare(args.lightweight, args.standard, catalog)
        except (OSError, ValueError) as error:
            print(f"score-grammar: {error}", file=sys.stderr)
            return 2
        print(json.dumps(report, indent=2))
        return 0
    if args.command == "optimize-prompt":
        print(optimize_prompt(args.prompt).model_dump_json(indent=2))
        return 0
    if args.command == "benchmark":
        if args.live:
            anthropic_catalog = [model for model in catalog if model.provider == "anthropic"]
            with closing(AnthropicProvider(catalog=anthropic_catalog)) as provider:
                print(benchmark(args.dataset, anthropic_catalog, provider))
        else:
            print(benchmark(args.dataset, catalog))
        return 0
    if args.command in {"analyze", "run"}:
        catalog, policy_active = apply_model_allowlist(
            catalog, os.environ.get("TOKENWISE_ALLOWED_MODELS")
        )
        catalog = [m for m in catalog if args.tool in m.cli_models]
    try:
        classification, confidence = default_hybrid().classify_with_confidence(args.task)
        max_effort = max_effort_policy(
            classification.category,
            os.environ.get("TOKENWISE_MAX_EFFORT"),
            os.environ.get("TOKENWISE_MAX_EFFORT_BY_CATEGORY"),
        )
        usage_path = Path(os.environ.get("TOKENWISE_USAGE_DB", "tokenwise-usage.db"))
        if usage_path.exists():
            with closing(UsageLog(usage_path)) as usage_log:
                quality_rates = usage_log.feedback_success_rates(classification.category)
        else:
            quality_rates = {}
        recommendation = recommend(
            args.task,
            catalog,
            classifier=lambda task: classification,
            confidence=confidence,
            quality_rates=quality_rates,
            max_effort=max_effort,
        )
    except ValueError as error:
        print(f"tokenwise: {error}", file=sys.stderr)
        return 2
    except NoContextWindowModelError as error:
        print(f"tokenwise: {error}", file=sys.stderr)
        return 2
    except NoCapableModelError as error:
        if policy_active:
            print("tokenwise: no allowed model meets this task's requirements", file=sys.stderr)
        else:
            print(f"tokenwise: {error}", file=sys.stderr)
        return 2
    if args.command == "analyze":
        print(recommendation.model_dump_json(indent=2))
        return 0
    model = next(m for m in catalog if m.id == recommendation.model_id)
    alias = model.cli_models[args.tool]
    print(
        f"tokenwise → model: {alias} | effort: {recommendation.effort} | "
        f"estimated cost: ${recommendation.estimated_cost_usd:.4f}",
        file=sys.stderr,
    )
    if args.tool == "codex":
        command = build_codex_command(alias, recommendation.effort, args.task)
    else:
        command = build_claude_command(alias, args.task, recommendation.effort)
    return runner(command)
