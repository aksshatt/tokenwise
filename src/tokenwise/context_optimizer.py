import re

from pydantic import BaseModel

from tokenwise.estimator import estimate_input_tokens

_WORD = re.compile(r"[a-zA-Z0-9_]+")
_STOP_WORDS = {"and", "for", "from", "into", "the", "this", "with"}


class ContextFile(BaseModel):
    path: str
    content: str


class ContextSuggestion(BaseModel):
    selected_files: list[ContextFile]
    omitted_paths: list[str]
    estimated_tokens: int
    token_budget: int


def _terms(text: str) -> set[str]:
    return {
        word.casefold()
        for word in _WORD.findall(text)
        if len(word) > 2 and word.casefold() not in _STOP_WORDS
    }


def _score(task_terms: set[str], file: ContextFile) -> int:
    return len(task_terms & (_terms(file.path) | _terms(file.content)))


def rank_files(task: str, files: list[ContextFile]) -> list[ContextFile]:
    """Order files by overlap with task terms in their paths and contents."""
    task_terms = _terms(task)
    return sorted(files, key=lambda file: (-_score(task_terms, file), file.path.casefold()))


def select_files(task: str, files: list[ContextFile], token_budget: int) -> ContextSuggestion:
    """Select ranked whole files without exceeding a rough token budget."""
    if token_budget < 0:
        raise ValueError("token_budget must be non-negative")

    selected = []
    omitted = []
    estimated_tokens = 0
    task_terms = _terms(task)
    for file in rank_files(task, files):
        if _score(task_terms, file) == 0:
            omitted.append(file.path)
            continue
        file_tokens = estimate_input_tokens(f"{file.path}\n{file.content}")
        if estimated_tokens + file_tokens <= token_budget:
            selected.append(file)
            estimated_tokens += file_tokens
        else:
            omitted.append(file.path)

    return ContextSuggestion(
        selected_files=selected,
        omitted_paths=omitted,
        estimated_tokens=estimated_tokens,
        token_budget=token_budget,
    )
