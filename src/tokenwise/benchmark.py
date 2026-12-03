import csv
from pathlib import Path

from tokenwise.catalog import Model, Tier, capable_models
from tokenwise.classifier import profile
from tokenwise.estimator import estimate_cost
from tokenwise.ml_classifier import default_hybrid
from tokenwise.recommender import recommend

DATASET = Path(__file__).with_name("data") / "benchmark.csv"


def benchmark(path: Path, catalog: list[Model]) -> str:
    routed = baseline = 0.0
    matches = count = 0
    advanced = capable_models(catalog, Tier.ADVANCED)
    with path.open(newline="") as source:
        for case in csv.DictReader(source):
            plan = recommend(case["text"], catalog, default_hybrid().classify)
            routed += plan.estimated_cost_usd
            baseline += min(estimate_cost(model, plan.estimate) for model in advanced)
            matches += plan.tier == profile(case["category"]).tier
            count += 1
    return (
        "| Tasks | Tier matches | Routed estimate | Advanced estimate | Estimated savings |\n"
        "|---:|---:|---:|---:|---:|\n"
        f"| {count} | {matches}/{count} | ${routed:.6f} | ${baseline:.6f} | "
        f"${baseline - routed:.6f} |\n\nAnswer quality: unmeasured (offline)."
    )
