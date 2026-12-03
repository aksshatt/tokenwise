from tokenwise.catalog import Tier
from tokenwise.classifier import Classification, Effort, classify, profile


def test_grammar_fix_is_lightweight_with_minimal_effort():
    assert classify("Correct the grammar in this paragraph") == Classification(
        category="grammar", tier=Tier.LIGHTWEIGHT, effort=Effort.MINIMAL
    )


def test_unrecognised_task_defaults_to_standard_medium():
    assert classify("Tell me something interesting") == Classification(
        category="general", tier=Tier.STANDARD, effort=Effort.MEDIUM
    )


def test_rename_is_lightweight_with_minimal_effort():
    assert classify("Rename variable usr to user") == Classification(
        category="rename", tier=Tier.LIGHTWEIGHT, effort=Effort.MINIMAL
    )


def test_documentation_is_standard_with_low_effort():
    assert classify("Generate documentation for the billing module") == Classification(
        category="documentation", tier=Tier.STANDARD, effort=Effort.LOW
    )


def test_crud_api_is_standard_with_low_effort():
    assert classify("Generate a CRUD API for products") == Classification(
        category="crud_api", tier=Tier.STANDARD, effort=Effort.LOW
    )


def test_simple_ui_bug_is_standard_with_low_effort():
    assert classify("Fix a simple UI bug on the login button") == Classification(
        category="ui_bug", tier=Tier.STANDARD, effort=Effort.LOW
    )


def test_complex_debugging_is_advanced_with_high_effort():
    assert classify("Debug complex backend logic in the payment service") == Classification(
        category="complex_debug", tier=Tier.ADVANCED, effort=Effort.HIGH
    )


def test_repository_analysis_is_advanced_with_high_effort():
    assert classify("Analyze the entire repository for dead code") == Classification(
        category="repo_analysis", tier=Tier.ADVANCED, effort=Effort.HIGH
    )


def test_architecture_design_is_advanced_with_high_effort():
    assert classify("Design distributed system architecture for orders") == Classification(
        category="architecture", tier=Tier.ADVANCED, effort=Effort.HIGH
    )


def test_profile_maps_category_to_its_tier_and_effort():
    assert profile("complex_debug") == Classification(
        category="complex_debug", tier=Tier.ADVANCED, effort=Effort.HIGH
    )
    assert profile("general") == classify("Tell me something interesting")
