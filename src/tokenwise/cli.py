import argparse

from tokenwise.catalog import default_catalog
from tokenwise.recommender import recommend


def build_claude_command(model_alias: str, task: str) -> list[str]:
    return ["claude", "--model", model_alias, task]


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="tokenwise")
    commands = parser.add_subparsers(dest="command", required=True)
    analyze = commands.add_parser("analyze", help="Recommend model and effort for a task")
    analyze.add_argument("task")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    print(recommend(args.task, default_catalog()).model_dump_json(indent=2))
    return 0
