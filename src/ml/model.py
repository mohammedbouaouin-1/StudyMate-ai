from dataclasses import dataclass

import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, f1_score, roc_auc_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

FEATURE_COLUMNS = [
    "attempts_count",
    "prev_success_rate",
    "days_since_last",
    "difficulty_code",
]
FEATURE_LABELS = {
    "attempts_count": "Nombre de tentatives",
    "prev_success_rate": "Taux précédent",
    "days_since_last": "Jours depuis révision",
    "difficulty_code": "Difficulté",
}
TARGET_COLUMN = "will_succeed"


@dataclass(frozen=True)
class ModelBenchmark:
    model_name: str
    accuracy: float
    f1: float
    roc_auc: float


class MasteryPredictor:
    def __init__(self, random_state: int = 42) -> None:
        self.random_state = random_state
        self.model: Pipeline | RandomForestClassifier | None = None
        self.rf_feature_importances: dict[str, float] = {}

    def evaluate_models(self, df: pd.DataFrame) -> list[ModelBenchmark]:
        x = df[FEATURE_COLUMNS]
        y = df[TARGET_COLUMN]

        x_train, x_test, y_train, y_test = train_test_split(
            x,
            y,
            test_size=0.25,
            random_state=self.random_state,
            stratify=y,
        )

        benchmarks: list[ModelBenchmark] = []

        # Baseline simple : prédit la réussite si le taux précédent >= 0.5
        baseline_probs = x_test["prev_success_rate"].to_numpy()
        baseline_preds = (baseline_probs >= 0.5).astype(int)
        benchmarks.append(
            ModelBenchmark(
                model_name="Baseline (règle taux >= 50%)",
                accuracy=round(float(accuracy_score(y_test, baseline_preds)), 4),
                f1=round(float(f1_score(y_test, baseline_preds)), 4),
                roc_auc=round(float(roc_auc_score(y_test, baseline_probs)), 4),
            )
        )

        candidates = {
            "LogisticRegression": Pipeline(
                [
                    ("scaler", StandardScaler()),
                    ("clf", LogisticRegression(random_state=self.random_state)),
                ]
            ),
            "RandomForest": RandomForestClassifier(
                n_estimators=100,
                max_depth=6,
                random_state=self.random_state,
            ),
        }

        best_auc = -1.0
        for name, estimator in candidates.items():
            estimator.fit(x_train, y_train)
            preds = estimator.predict(x_test)
            probs = estimator.predict_proba(x_test)[:, 1]
            auc = float(roc_auc_score(y_test, probs))

            benchmarks.append(
                ModelBenchmark(
                    model_name=name,
                    accuracy=round(float(accuracy_score(y_test, preds)), 4),
                    f1=round(float(f1_score(y_test, preds)), 4),
                    roc_auc=round(auc, 4),
                )
            )
            if isinstance(estimator, RandomForestClassifier):
                self.rf_feature_importances = {
                    FEATURE_LABELS[col]: round(float(val), 4)
                    for col, val in zip(FEATURE_COLUMNS, estimator.feature_importances_, strict=True)
                }
            if auc > best_auc:
                best_auc = auc
                self.model = estimator

        return benchmarks

    def get_feature_importances(self) -> pd.DataFrame:
        if not self.rf_feature_importances:
            return pd.DataFrame(columns=["Variable", "Importance"])
        rows = [
            {"Variable": name, "Importance": score}
            for name, score in sorted(
                self.rf_feature_importances.items(),
                key=lambda item: item[1],
                reverse=True,
            )
        ]
        return pd.DataFrame(rows)

    def predict_success_probability(
        self,
        attempts_count: int,
        prev_success_rate: float,
        days_since_last: float,
        difficulty_code: int = 1,
    ) -> float:
        if self.model is None:
            raise ValueError("Le modèle doit d'abord être entraîné via evaluate_models().")

        sample = pd.DataFrame(
            [
                {
                    "attempts_count": attempts_count,
                    "prev_success_rate": prev_success_rate,
                    "days_since_last": days_since_last,
                    "difficulty_code": difficulty_code,
                }
            ]
        )
        return round(float(self.model.predict_proba(sample)[0, 1]), 4)
