from tokenwise.classifier import classify, profile
from tokenwise.ml_classifier import HybridClassifier, MlClassifier, load_examples


def test_bundled_examples_cover_every_category_with_several_each():
    examples = load_examples()
    categories = [category for _, category in examples]

    assert set(categories) == {
        "grammar",
        "rename",
        "documentation",
        "crud_api",
        "ui_bug",
        "complex_debug",
        "repo_analysis",
        "architecture",
        "general",
    }
    assert min(categories.count(c) for c in set(categories)) >= 10


def test_trained_model_predicts_category_with_confidence_for_unseen_wording():
    model = MlClassifier.train(load_examples())

    category, confidence = model.predict("Please proofread this paragraph for spelling mistakes")

    assert category == "grammar"
    assert 0 < confidence <= 1


class StubModel:
    def __init__(self, category: str, confidence: float) -> None:
        self.answer = (category, confidence)

    def predict(self, text: str) -> tuple[str, float]:
        return self.answer


def test_hybrid_uses_ml_category_when_confident():
    hybrid = HybridClassifier(StubModel("grammar", 0.9), threshold=0.2)

    assert hybrid.classify("Polish the wording of this email") == profile("grammar")


def test_hybrid_falls_back_to_rules_when_not_confident():
    hybrid = HybridClassifier(StubModel("architecture", 0.1), threshold=0.2)

    assert hybrid.classify("Rename variable usr to user") == classify("Rename variable usr to user")
