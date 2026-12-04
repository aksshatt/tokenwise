import argparse
import json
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
from tokenwise.recommender import recommend


def build_claude_command(model_alias: str, task: str) -> list[str]:
    return ["claude", "--model", model_alias, task]


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="tokenwise")
    commands = parser.add_subparsers(dest="command", required=True)
    grammar = commands.add_parser("score-grammar", help="Compare two saved grammar runs offline")
    grammar.add_argument("lightweight", type=Path)
    grammar.add_argument("standard", type=Path)
    bench = commands.add_parser("benchmark", help="Compare routing costs on labelled tasks")
    bench.add_argument("--live", action="store_true", help="Score two paid completions per task")
    bench.add_argument("--dataset", type=Path, default=DATASET)
    analyze = commands.add_parser("analyze", help="Recommend model and effort for a task")
    analyze.add_argument("task")
    run = commands.add_parser("run", help="Launch an AI tool with the recommended model")
    run.add_argument("tool", choices=["claude"])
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
    if args.command == "benchmark":
        if args.live:
            with closing(AnthropicProvider(catalog=catalog)) as provider:
                print(benchmark(args.dataset, catalog, provider))
        else:
            print(benchmark(args.dataset, catalog))
        return 0
    if args.command == "run":
        catalog = [m for m in catalog if args.tool in m.cli_models]
    recommendation = recommend(args.task, catalog, classifier=default_hybrid().classify)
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
    return runner(build_claude_command(alias, args.task))
