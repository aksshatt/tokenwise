from tokenwise.catalog import Model, Tier, capable_models, default_catalog, load_catalog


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


def _model(id: str, tier: Tier) -> Model:
    return Model(
        id=id,
        provider="acme",
        tier=tier,
        input_per_mtok=1.0,
        output_per_mtok=1.0,
        context_window=100_000,
        effort_levels=["low"],
    )


def test_capable_models_includes_equal_and_higher_tiers_only():
    small = _model("small", Tier.LIGHTWEIGHT)
    mid = _model("mid", Tier.STANDARD)
    big = _model("big", Tier.ADVANCED)

    assert capable_models([small, mid, big], Tier.STANDARD) == [mid, big]


def test_default_catalog_covers_every_tier():
    tiers = {model.tier for model in default_catalog()}

    assert tiers == set(Tier)


def test_model_parses_per_surface_cli_names(tmp_path):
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
    effort_levels: [minimal]
    cli_models: {claude: small}
"""
    )

    assert load_catalog(path)[0].cli_models == {"claude": "small"}
