from src.ml.model import MasteryPredictor
from src.ml.simulator import compare_revision_strategies, generate_training_dataset


def test_compare_revision_strategies_returns_expected_columns() -> None:
    df = compare_revision_strategies(n_students=10, n_topics=5, n_sessions=12, seed=42)

    assert len(df) == 10
    assert {
        "student_id",
        "maitrise_moyenne_lineaire",
        "maitrise_moyenne_adaptative",
        "maitrise_min_lineaire",
        "maitrise_min_adaptative",
    }.issubset(df.columns)
    assert df["maitrise_min_adaptative"].mean() >= df["maitrise_min_lineaire"].mean()


def test_mastery_predictor_trains_and_predicts_probability() -> None:
    dataset = generate_training_dataset(n_students=25, n_topics=5, n_sessions=15, seed=42)
    predictor = MasteryPredictor(random_state=42)
    benchmarks = predictor.evaluate_models(dataset)

    assert len(benchmarks) == 3
    assert all(0.0 <= b.roc_auc <= 1.0 for b in benchmarks)

    low_prob = predictor.predict_success_probability(
        attempts_count=5,
        prev_success_rate=0.15,
        days_since_last=7,
        difficulty_code=2,
    )
    high_prob = predictor.predict_success_probability(
        attempts_count=5,
        prev_success_rate=0.95,
        days_since_last=1,
        difficulty_code=0,
    )
    assert 0.0 <= low_prob < high_prob <= 1.0
