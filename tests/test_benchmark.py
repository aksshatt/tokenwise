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
