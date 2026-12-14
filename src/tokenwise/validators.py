import json
import re

_JSON_REQUEST = re.compile(
    r"\b(?:return|respond|output|produce|emit|format)\b.{0,60}\bjson\b"
    r"|\bjson\b.{0,60}\b(?:response|output|format)\b",
    re.IGNORECASE | re.DOTALL,
)


def validate_output(task: str, text: str) -> bool:
    """Validate JSON syntax when the task explicitly asks for JSON output."""
    if not _JSON_REQUEST.search(task):
        return True

    try:
        json.loads(text)
    except json.JSONDecodeError:
        return False
    return True
