from tokenwise.catalog import Model, Tier
from tokenwise.recommender import recommend


def _model(id: str, tier: Tier, input_price: float, output_price: float) -> Model:
    return Model(
        id=id,
        provider="acme",
        tier=tier,
        input_per_mtok=input_price,
        output_per_mtok=output_price,
        context_window=200_000,
        effort_levels=["minimal", "low", "medium", "high", "max"],
    )


def test_recommends_cheapest_model_that_meets_the_task_tier():
    catalog = [
        _model("big", Tier.ADVANCED, 15.0, 75.0),
        _model("mid", Tier.STANDARD, 3.0, 15.0),
        _model("small", Tier.LIGHTWEIGHT, 1.0, 5.0),
    ]

    assert recommend("Fix a simple UI bug on the login button", catalog).model_id == "mid"
