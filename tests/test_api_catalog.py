from tokenwise.api import _available_catalog


def test_available_catalog_uses_only_configured_openai_provider(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")

    catalog = _available_catalog()

    assert catalog
    assert {model.provider for model in catalog} == {"openai"}
