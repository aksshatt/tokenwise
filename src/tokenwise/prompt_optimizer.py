import re
from collections.abc import Callable
from difflib import unified_diff

from pydantic import BaseModel

from tokenwise.estimator import estimate_input_tokens

_SENTENCE_BOUNDARY = re.compile(r"(?<=[.!?])\s+")
_POLITE_PREFIX = re.compile(r"^please\s+", re.IGNORECASE)
_LIST_MARKER = re.compile(r"^(\s*[-*+•]\s+)")
_FENCE_MARKER = re.compile(r"^\s*(`{3,}|~{3,})")


class PromptOptimization(BaseModel):
    original: str
    proposed: str
    optimized: str
    diff: str
    requirements: list[str]
    proposed_requirements: list[str]
    lost_requirements: list[str]
    accepted: bool
    tokens_before: int
    tokens_after: int
    tokens_saved: int


def _sentences(text: str) -> list[str]:
    return [sentence.strip() for sentence in _SENTENCE_BOUNDARY.split(text) if sentence.strip()]


def _fence_marker(line: str) -> str | None:
    match = _FENCE_MARKER.match(line)
    return match.group(1) if match else None


def _requirement_sentences(text: str):
    lines = text.splitlines() or [text]
    index = 0
    while index < len(lines):
        line = lines[index]
        marker = _fence_marker(line)
        if marker:
            block = [line]
            index += 1
            while index < len(lines):
                block.append(lines[index])
                closing = _fence_marker(lines[index])
                index += 1
                if closing and closing[0] == marker[0] and len(closing) >= len(marker):
                    break
            yield "\n".join(block)
            continue
        body = _LIST_MARKER.sub("", line, count=1)
        yield from _sentences(body)
        index += 1


def _remove_filler(sentence: str) -> str:
    cleaned = _POLITE_PREFIX.sub("", sentence.strip())
    return cleaned[:1].upper() + cleaned[1:] if cleaned else cleaned


def _requirement_key(sentence: str) -> str:
    lines = sentence.splitlines()
    if lines and _fence_marker(lines[0]):
        return sentence.replace("\r\n", "\n")
    return " ".join(_remove_filler(sentence).rstrip(".!?").split()).casefold()


def extract_requirements(prompt: str) -> list[str]:
    requirements = []
    seen = set()
    for sentence in _requirement_sentences(prompt):
        is_code = bool(sentence.splitlines() and _fence_marker(sentence.splitlines()[0]))
        requirement = sentence if is_code else _remove_filler(sentence).rstrip(".!?").strip()
        key = _requirement_key(requirement)
        if key and key not in seen:
            requirements.append(requirement)
            seen.add(key)
    return requirements


def optimize_prompt(
    prompt: str, rewriter: Callable[[str], str] | None = None
) -> PromptOptimization:
    original_requirements = extract_requirements(prompt)
    if rewriter is not None:
        proposed = rewriter(prompt)
    elif "\n" in prompt:
        lines = prompt.splitlines()
        separator = "\r\n" if "\r\n" in prompt else "\n"
        trailing_separator = prompt.endswith(("\n", "\r"))
        proposed_lines = []
        seen = set()
        fence: str | None = None
        for line in lines:
            marker = _fence_marker(line)
            if marker:
                if fence is None:
                    fence = marker
                elif marker[0] == fence[0] and len(marker) >= len(fence):
                    fence = None
                proposed_lines.append(line)
                continue
            if fence:
                proposed_lines.append(line)
                continue
            if not line.strip():
                proposed_lines.append(line)
                continue
            marker = _LIST_MARKER.match(line)
            prefix = marker.group(1) if marker else ""
            cleaned = _remove_filler(line[len(prefix) :])
            key = _requirement_key(cleaned)
            if key not in seen:
                proposed_lines.append(prefix + cleaned)
                seen.add(key)
        proposed = separator.join(proposed_lines)
        if trailing_separator and proposed_lines:
            proposed += separator
    else:
        proposed_sentences = []
        seen = set()
        for sentence in _sentences(prompt):
            cleaned = _remove_filler(sentence)
            key = _requirement_key(cleaned)
            if key not in seen:
                proposed_sentences.append(cleaned)
                seen.add(key)
        proposed = " ".join(proposed_sentences)
    proposed_requirements = extract_requirements(proposed)
    proposed_keys = {_requirement_key(requirement) for requirement in proposed_requirements}
    lost = [req for req in original_requirements if _requirement_key(req) not in proposed_keys]
    accepted = not lost
    optimized = proposed if accepted else prompt
    diff = "\n".join(
        unified_diff(
            prompt.splitlines(), proposed.splitlines(), fromfile="original", tofile="proposed"
        )
    )
    tokens_before = estimate_input_tokens(prompt)
    tokens_after = estimate_input_tokens(optimized)
    return PromptOptimization(
        original=prompt,
        proposed=proposed,
        optimized=optimized,
        diff=diff,
        requirements=original_requirements,
        proposed_requirements=proposed_requirements,
        lost_requirements=lost,
        accepted=accepted,
        tokens_before=tokens_before,
        tokens_after=tokens_after,
        tokens_saved=tokens_before - tokens_after,
    )
