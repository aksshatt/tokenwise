import json
import re

from pydantic import BaseModel


class HistoryReview(BaseModel):
    estimated_tokens: int
    content_kind: str
    oversized: bool
    suggestion: str


def review_history(history: str, token_limit: int = 8_000) -> HistoryReview:
    estimated_tokens = (len(history) + 3) // 4
    try:
        json.loads(history)
        content_kind = "json"
    except (json.JSONDecodeError, TypeError):
        lines = history.splitlines()
        log_lines = sum(
            bool(re.search(r"\b(error|warn|traceback|exception|DEBUG|INFO)\b", line, re.I))
            for line in lines
        )
        content_kind = "log" if lines and log_lines / len(lines) >= 0.2 else "text"

    oversized = estimated_tokens > token_limit
    if oversized and content_kind == "log":
        suggestion = "Summarize the error, relevant stack frames, and a short surrounding excerpt."
    elif oversized and content_kind == "json":
        suggestion = "Keep only the relevant objects or fields and remove repeated records."
    elif oversized:
        suggestion = (
            "Summarize earlier turns and keep the current goal, constraints, and recent context."
        )
    else:
        suggestion = "The paste is within the configured token budget."
    return HistoryReview(
        estimated_tokens=estimated_tokens,
        content_kind=content_kind,
        oversized=oversized,
        suggestion=suggestion,
    )
