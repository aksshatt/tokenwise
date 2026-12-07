import re
from collections.abc import Callable
from difflib import unified_diff

from pydantic import BaseModel

from tokenwise.estimator import estimate_input_tokens

_SENTENCE_BOUNDARY = re.compile(r"(?<=[.!?])\s+")
_POLITE_PREFIX = re.compile(r"^please\s+", re.IGNORECASE)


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


def _remove_filler(sentence: str) -> str:
    cleaned = _POLITE_PREFIX.sub("", sentence.strip())
    return cleaned[:1].upper() + cleaned[1:] if cleaned else cleaned


def _requirement_key(sentence: str) -> str:
    return " ".join(_remove_filler(sentence).rstrip(".!?").split()).casefold()


def extract_requirements(prompt: str) -> list[str]:
    requirements = []
    seen = set()
    for sentence in _sentences(prompt):
        requirement = _remove_filler(sentence).rstrip(".!?").strip()
        key = " ".join(requirement.split()).casefold()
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
        proposed = prompt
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
