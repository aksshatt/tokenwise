import csv
from pathlib import Path

from tokenwise.catalog import Model, Tier, capable_models
from tokenwise.classifier import profile
from tokenwise.estimator import Estimate, estimate_cost
from tokenwise.gateway import Provider
from tokenwise.ml_classifier import default_hybrid
from tokenwise.recommender import recommend

DATASET = Path(__file__).with_name("data") / "benchmark.csv"


def benchmark(path: Path, catalog: list[Model], provider: Provider | None = None) -> str:
    routed = baseline = 0.0
    matches = count = 0
    correct = {"Routed": 0, "Advanced": 0}
    spend = {"Routed": 0.0, "Advanced": 0.0}
    models = {m.id: m for m in catalog}
    advanced = capable_models(catalog, Tier.ADVANCED)
    with path.open(newline="") as source:
        for case in csv.DictReader(source):
            plan = recommend(case["text"], catalog, default_hybrid().classify)
            routed += plan.estimated_cost_usd
            top = min(advanced, key=lambda m: estimate_cost(m, plan.estimate))
            baseline += estimate_cost(top, plan.estimate)
            if provider:
                for label, model in (("Routed", models[plan.model_id]), ("Advanced", top)):
                    answer = provider.complete(model.id, case["text"])
                    correct[label] += answer.text.strip() == case["answer"].strip()
                    spend[label] += estimate_cost(
                        model,
                        Estimate(
                            input_tokens=answer.input_tokens,
                            output_tokens=answer.output_tokens,
                            reasoning_tokens=0,
                        ),
                    )

            matches += plan.tier == profile(case["category"]).tier
            count += 1
    report = (
        "| Tasks | Tier matches | Routed estimate | Advanced estimate | Estimated savings |\n"
        "|---:|---:|---:|---:|---:|\n"
        f"| {count} | {matches}/{count} | ${routed:.6f} | ${baseline:.6f} | "
        f"${baseline - routed:.6f} |"
    )
    if provider is None:
        return report + "\n\nAnswer quality: unmeasured (offline)."
    rows = [f"| {label} | {correct[label]}/{count} | ${spend[label]:.6f} |" for label in correct]
    return (
        report
        + "\n\n| Policy | Exact answers | Token cost at catalog prices |\n|---|---:|---:|\n"
        + "\n".join(rows)
    )
