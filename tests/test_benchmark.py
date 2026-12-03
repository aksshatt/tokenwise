import csv

from tokenwise.cli import main


def test_offline_benchmark_compares_same_token_budget_with_advanced(tmp_path, capsys):
    path = tmp_path / "cases.csv"
    with path.open("w") as f:
        writer = csv.writer(f)
        writer.writerow(["text", "category", "answer"])
        writer.writerow(["Correct the grammar in this paragraph", "grammar", "edited"])
    assert main(["benchmark", "--dataset", str(path)]) == 0
    report = capsys.readouterr().out
    assert "| 1 | 1/1 | $0.001510 | $0.022650 | $0.021140 |" in report
    assert "Answer quality: unmeasured" in report


def test_bundled_benchmark_contains_200_distinct_scored_tasks():
    from tokenwise.benchmark import DATASET
    from tokenwise.ml_classifier import load_examples

    with DATASET.open() as source:
        rows = list(csv.DictReader(source))
    texts = {row["text"] for row in rows}
    assert len(rows) == len(texts) == 200
    assert all(row["answer"].strip() and row["category"] for row in rows)
    assert texts.isdisjoint(text for text, _ in load_examples())


def test_live_benchmark_scores_both_answers_and_prices_reported_usage(
    tmp_path, monkeypatch, capsys
):
    from tokenwise.anthropic_provider import AnthropicProvider
    from tokenwise.gateway import Completion

    path = tmp_path / "tasks.csv"
    path.write_text("text,category,answer\nCorrect the grammar in this paragraph,grammar,yes\n")
    calls = []
    monkeypatch.setenv("ANTHROPIC_API_KEY", "dummy")

    def complete(self, model_id, prompt):
        calls.append(model_id)
        return Completion(
            text="yes" if model_id == "claude-opus" else "no", input_tokens=10, output_tokens=2
        )

    monkeypatch.setattr(AnthropicProvider, "complete", complete)
    assert main(["benchmark", "--live", "--dataset", str(path)]) == 0
    assert calls == ["claude-haiku", "claude-opus"]
    report = capsys.readouterr().out
    assert "| Routed | 0/1 | $0.000020 |" in report
    assert "| Advanced | 1/1 | $0.000300 |" in report
