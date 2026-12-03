import csv
from pathlib import Path

_DATASET = Path(__file__).parent / "data" / "labelled_tasks.csv"


def load_examples(path: Path = _DATASET) -> list[tuple[str, str]]:
    with path.open(newline="") as f:
        return [(row["text"], row["category"]) for row in csv.DictReader(f)]
