def build_claude_command(model_alias: str, task: str) -> list[str]:
    return ["claude", "--model", model_alias, task]
