from tokenwise.ml_classifier import MlClassifier, load_examples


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
