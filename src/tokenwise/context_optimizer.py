import ast
import re
from pathlib import PurePosixPath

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


def _module_name(path: str) -> str:
    parts = list(PurePosixPath(path).with_suffix("").parts)
    if parts and parts[0] == "src":
        parts.pop(0)
    if parts and parts[-1] == "__init__":
        parts.pop()
    return ".".join(parts)


def _imports(file: ContextFile) -> set[str]:
    try:
        tree = ast.parse(file.content)
    except SyntaxError:
        return set()

    imports = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imports.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            module_parts = (node.module or "").split(".") if node.module else []
            if node.level:
                package = _module_name(file.path).split(".")[:-1]
                module_parts = package[: max(0, len(package) - node.level + 1)] + module_parts
            module = ".".join(part for part in module_parts if part)
            if module:
                imports.add(module)
            for alias in node.names:
                imported = ".".join(part for part in (module, alias.name) if part)
                if imported:
                    imports.add(imported)
    return imports


def _relevance_scores(task: str, files: list[ContextFile]) -> dict[str, int]:
    task_terms = _terms(task)
    scores = {file.path: _score(task_terms, file) for file in files}
    module_paths = {_module_name(file.path): file.path for file in files}
    files_by_path = {file.path: file for file in files}
    pending = [file.path for file in files if scores[file.path] > 0]
    visited = set()
    while pending:
        source_path = pending.pop()
        if source_path in visited:
            continue
        visited.add(source_path)
        source = files_by_path[source_path]
        for imported in _imports(source):
            target_path = module_paths.get(imported)
            if target_path is not None:
                if scores[target_path] == 0:
                    scores[target_path] = 1
                if target_path not in visited:
                    pending.append(target_path)
    return scores


def rank_files(task: str, files: list[ContextFile]) -> list[ContextFile]:
    """Order files by task-term overlap and transitive Python imports."""
    scores = _relevance_scores(task, files)
    return sorted(files, key=lambda file: (-scores[file.path], file.path.casefold()))


def select_files(task: str, files: list[ContextFile], token_budget: int) -> ContextSuggestion:
    """Select ranked whole files without exceeding a rough token budget."""
    if token_budget < 0:
        raise ValueError("token_budget must be non-negative")

    selected = []
    omitted = []
    estimated_tokens = 0
    scores = _relevance_scores(task, files)
    ranked = sorted(files, key=lambda file: (-scores[file.path], file.path.casefold()))
    for file in ranked:
        if scores[file.path] == 0:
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
