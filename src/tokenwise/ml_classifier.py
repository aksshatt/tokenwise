import csv
from functools import cache
from pathlib import Path
from typing import Protocol

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import FeatureUnion, Pipeline

from tokenwise.classifier import Classification, classify, profile

_DATASET = Path(__file__).parent / "data" / "labelled_tasks.csv"


def load_examples(path: Path = _DATASET) -> list[tuple[str, str]]:
    with path.open(newline="") as f:
        return [(row["text"], row["category"]) for row in csv.DictReader(f)]


class MlClassifier:
    """TF-IDF features (word + character n-grams) with logistic regression."""

    def __init__(self, pipeline: Pipeline) -> None:
        self._pipeline = pipeline

    @classmethod
    def train(cls, examples: list[tuple[str, str]]) -> "MlClassifier":
        texts, labels = zip(*examples, strict=True)
        pipeline = Pipeline(
            [
                (
                    "features",
                    FeatureUnion(
                        [
                            ("words", TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True)),
                            (
                                "chars",
                                TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5)),
                            ),
                        ]
                    ),
                ),
                ("model", LogisticRegression(max_iter=1000, C=10)),
            ]
        )
        pipeline.fit(texts, labels)
        return cls(pipeline)

    def predict(self, text: str) -> tuple[str, float]:
        probabilities = self._pipeline.predict_proba([text])[0]
        best = probabilities.argmax()
        return str(self._pipeline.classes_[best]), float(probabilities[best])


class _Predictor(Protocol):
    def predict(self, text: str) -> tuple[str, float]: ...


# Chosen by 5-fold cross-validation on the bundled dataset (best of 0-0.5; differences are small).
DEFAULT_THRESHOLD = 0.2


class HybridClassifier:
    """ML category when confident enough, keyword rules otherwise."""

    def __init__(self, model: _Predictor, threshold: float = DEFAULT_THRESHOLD) -> None:
        self._model = model
        self._threshold = threshold

    def classify(self, text: str) -> Classification:
        return self.classify_with_confidence(text)[0]

    def classify_with_confidence(self, text: str) -> tuple[Classification, float]:
        category, confidence = self._model.predict(text)
        if confidence >= self._threshold:
            return profile(category), confidence
        return classify(text), confidence


@cache
def default_hybrid() -> HybridClassifier:
    """Hybrid classifier trained once on the bundled dataset."""
    return HybridClassifier(MlClassifier.train(load_examples()))
