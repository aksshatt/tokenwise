from tokenwise.catalog import Model, Tier, load_catalog


def test_load_catalog_parses_models_from_yaml(tmp_path):
    path = tmp_path / "catalog.yaml"
    path.write_text(
        """
models:
  - id: small-1
    provider: acme
    tier: lightweight
    input_per_mtok: 1.0
    output_per_mtok: 5.0
    context_window: 200000
    effort_levels: [minimal, low]
"""
    )

    assert load_catalog(path) == [
        Model(
            id="small-1",
            provider="acme",
            tier=Tier.LIGHTWEIGHT,
            input_per_mtok=1.0,
            output_per_mtok=5.0,
            context_window=200_000,
            effort_levels=["minimal", "low"],
        )
    ]
