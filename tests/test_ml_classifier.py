from sklearn.model_selection import StratifiedKFold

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


def test_bundled_examples_have_at_least_three_hundred_unique_tasks():
    examples = load_examples()
    texts = [text for text, _ in examples]
    categories = [category for _, category in examples]

    assert len(examples) >= 300
    assert len(texts) == len(set(texts))
    assert min(categories.count(category) for category in set(categories)) >= 30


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


def test_hybrid_exposes_model_confidence_with_the_selected_classification():
    hybrid = HybridClassifier(StubModel("grammar", 0.9), threshold=0.2)

    classification, confidence = hybrid.classify_with_confidence("Polish the wording of this email")

    assert classification == profile("grammar")
    assert confidence == 0.9


def test_hybrid_falls_back_to_rules_when_not_confident():
    hybrid = HybridClassifier(StubModel("architecture", 0.1), threshold=0.2)

    assert hybrid.classify("Rename variable usr to user") == classify("Rename variable usr to user")


def test_hybrid_beats_rules_on_held_out_examples():
    """Quality gate: hold 80% hybrid accuracy and at least a 50-point rules margin."""
    examples = load_examples()
    labels = [category for _, category in examples]
    hybrid_hits = rules_hits = 0
    for train, test in StratifiedKFold(5, shuffle=True, random_state=0).split(examples, labels):
        hybrid = HybridClassifier(MlClassifier.train([examples[i] for i in train]))
        for i in test:
            text, category = examples[i]
            hybrid_hits += hybrid.classify(text).category == category
            rules_hits += classify(text).category == category

    hybrid_accuracy, rules_accuracy = hybrid_hits / len(examples), rules_hits / len(examples)
    assert hybrid_accuracy >= 0.80
    assert hybrid_accuracy - rules_accuracy >= 0.50
