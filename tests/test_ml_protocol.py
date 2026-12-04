import pandas as pd
import pytest

from src.ml.model import MasteryPredictor, split_students
from src.ml.simulator import generate_training_dataset


def test_group_split_and_reproducibility():
    data = generate_training_dataset(n_students=40, seed=42)
    train, test = split_students(data)
    assert set(train.student_id).isdisjoint(test.student_id)
    assert len(train) + len(test) == len(data)
    assert train.student_id.nunique() == 30
    assert test.student_id.nunique() == 10
    pd.testing.assert_frame_equal(data, generate_training_dataset(n_students=40, seed=42))


def test_metrics_and_interpretation():
    data = generate_training_dataset(n_students=40, seed=42)
    predictor = MasteryPredictor()
    benchmarks = predictor.evaluate_models(data)
    assert len(benchmarks) == 3
    assert benchmarks[0].cv_auc_mean is None
    for result in benchmarks:
        assert all(0 <= value <= 1 for value in (result.accuracy, result.f1, result.roc_auc, result.brier))
        assert sum(map(sum, predictor.confusions[result.model_name])) == predictor.split_summary["test_rows"]
    assert all(0 <= result.cv_auc_mean <= 1 for result in benchmarks[1:])
    assert len(predictor.get_logistic_coefficients()) == 4
    assert 0 <= predictor.predict_success_probability(3, 0.5, 2) <= 1
    with pytest.raises(ValueError):
        predictor.predict_success_probability(3, 1.5, 2)


def test_invalid_data_is_rejected():
    data = generate_training_dataset(n_students=40, seed=42)
    with pytest.raises(ValueError):
        split_students(data.drop(columns="student_id"))
    with pytest.raises(ValueError):
        split_students(data[data.student_id <= 2])
    with pytest.raises(ValueError):
        split_students(data.assign(prev_success_rate=2))
