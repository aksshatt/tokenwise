from tokenwise.catalog import Tier
from tokenwise.classifier import Classification, Effort, classify, profile


def test_grammar_fix_is_lightweight_with_minimal_effort():
    assert classify("Correct the grammar in this paragraph") == Classification(
        category="grammar", tier=Tier.LIGHTWEIGHT, effort=Effort.MINIMAL, complexity=1
    )


def test_unrecognised_task_defaults_to_standard_medium():
    assert classify("Tell me something interesting") == Classification(
        category="general", tier=Tier.STANDARD, effort=Effort.MEDIUM, complexity=3
    )


def test_rename_is_lightweight_with_minimal_effort():
    assert classify("Rename variable usr to user") == Classification(
        category="rename", tier=Tier.LIGHTWEIGHT, effort=Effort.MINIMAL, complexity=1
    )


def test_documentation_is_standard_with_low_effort():
    assert classify("Generate documentation for the billing module") == Classification(
        category="documentation", tier=Tier.STANDARD, effort=Effort.LOW, complexity=2
    )


def test_crud_api_is_standard_with_low_effort():
    assert classify("Generate a CRUD API for products") == Classification(
        category="crud_api", tier=Tier.STANDARD, effort=Effort.LOW, complexity=3
    )


def test_simple_ui_bug_is_standard_with_low_effort():
    assert classify("Fix a simple UI bug on the login button") == Classification(
        category="ui_bug", tier=Tier.STANDARD, effort=Effort.LOW, complexity=3
    )


def test_complex_debugging_is_advanced_with_high_effort():
    assert classify("Debug complex backend logic in the payment service") == Classification(
        category="complex_debug", tier=Tier.ADVANCED, effort=Effort.HIGH, complexity=4
    )


def test_repository_analysis_is_advanced_with_high_effort():
    assert classify("Analyze the entire repository for dead code") == Classification(
        category="repo_analysis", tier=Tier.ADVANCED, effort=Effort.HIGH, complexity=5
    )


def test_architecture_design_is_advanced_with_high_effort():
    assert classify("Design distributed system architecture for orders") == Classification(
        category="architecture", tier=Tier.ADVANCED, effort=Effort.HIGH, complexity=5
    )


def test_profile_maps_category_to_its_tier_and_effort():
    assert profile("complex_debug") == Classification(
        category="complex_debug", tier=Tier.ADVANCED, effort=Effort.HIGH, complexity=4
    )
    assert profile("general") == classify("Tell me something interesting")


def test_classification_has_category_based_complexity_from_one_to_five():
    assert {
        category: profile(category).complexity
        for category in [
            "grammar",
            "documentation",
            "ui_bug",
            "complex_debug",
            "architecture",
        ]
    } == {
        "grammar": 1,
        "documentation": 2,
        "ui_bug": 3,
        "complex_debug": 4,
        "architecture": 5,
    }
