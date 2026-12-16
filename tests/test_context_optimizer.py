from tokenwise.context_optimizer import ContextFile, rank_files, select_files


def test_rank_files_prefers_task_terms_in_path_and_contents():
    files = [
        ContextFile(path="README.md", content="How to install and run the service."),
        ContextFile(
            path="src/tokenwise/api.py",
            content="Validate API requests and report grammar errors.",
        ),
        ContextFile(path="src/tokenwise/auth.py", content="Verify API access tokens."),
    ]

    ranked = rank_files("Fix grammar validation in the API", files)

    assert [file.path for file in ranked] == [
        "src/tokenwise/api.py",
        "src/tokenwise/auth.py",
        "README.md",
    ]


def test_select_files_skips_oversized_candidate_and_stays_within_token_budget():
    files = [
        ContextFile(
            path="src/tokenwise/api.py",
            content="grammar validation " * 20,
        ),
        ContextFile(path="src/tokenwise/auth.py", content="API token"),
    ]

    suggestion = select_files("Fix API grammar validation", files, token_budget=8)

    assert [file.path for file in suggestion.selected_files] == ["src/tokenwise/auth.py"]
    assert suggestion.omitted_paths == ["src/tokenwise/api.py"]
    assert suggestion.estimated_tokens <= suggestion.token_budget == 8


def test_select_files_omits_files_with_no_task_term_overlap():
    files = [ContextFile(path="src/tokenwise/auth.py", content="Verify access tokens.")]

    suggestion = select_files("Improve grammar validation", files, token_budget=100)

    assert suggestion.selected_files == []
    assert suggestion.omitted_paths == ["src/tokenwise/auth.py"]


def test_select_files_includes_imported_python_dependencies_of_relevant_files():
    files = [
        ContextFile(
            path="src/tokenwise/api.py",
            content="from tokenwise.catalog import default_catalog\n",
        ),
        ContextFile(path="src/tokenwise/catalog.py", content="class Model: pass\n"),
        ContextFile(path="src/tokenwise/auth.py", content="class Token: pass\n"),
    ]

    suggestion = select_files("Update the API", files, token_budget=100)

    assert [file.path for file in suggestion.selected_files] == [
        "src/tokenwise/api.py",
        "src/tokenwise/catalog.py",
    ]
    assert suggestion.omitted_paths == ["src/tokenwise/auth.py"]


def test_select_files_resolves_relative_python_imports():
    files = [
        ContextFile(path="src/tokenwise/api.py", content="from .catalog import Model\n"),
        ContextFile(path="src/tokenwise/catalog.py", content="class Model: pass\n"),
    ]

    suggestion = select_files("Update the API", files, token_budget=100)

    assert [file.path for file in suggestion.selected_files] == [
        "src/tokenwise/api.py",
        "src/tokenwise/catalog.py",
    ]


def test_select_files_follows_transitive_python_imports():
    files = [
        ContextFile(path="src/tokenwise/auth.py", content="class Token: pass\n"),
        ContextFile(path="src/tokenwise/pricing.py", content="class Cost: pass\n"),
        ContextFile(
            path="src/tokenwise/catalog.py", content="from tokenwise.pricing import Cost\n"
        ),
        ContextFile(path="src/tokenwise/api.py", content="from tokenwise.catalog import Model\n"),
    ]

    suggestion = select_files("Update the API", files, token_budget=100)

    assert [file.path for file in suggestion.selected_files] == [
        "src/tokenwise/api.py",
        "src/tokenwise/catalog.py",
        "src/tokenwise/pricing.py",
    ]
    assert suggestion.omitted_paths == ["src/tokenwise/auth.py"]
