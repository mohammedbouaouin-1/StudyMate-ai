"""Prédiction expérimentale sur profils simulés, avec séparation par étudiant."""
from dataclasses import dataclass
from math import isfinite

import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, brier_score_loss, confusion_matrix, f1_score, roc_auc_score
from sklearn.model_selection import GroupShuffleSplit, StratifiedGroupKFold, cross_val_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

FEATURE_COLUMNS = [
    "attempts_count",
    "prev_success_rate",
    "days_since_last",
    "difficulty_code",
]
FEATURE_LABELS = {
    "attempts_count": "Nombre de réponses précédentes",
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
    brier: float
    cv_auc_mean: float | None = None
    cv_auc_std: float | None = None


def split_students(df: pd.DataFrame, seed: int = 42) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Aucun étudiant ne doit être présent à la fois en entraînement et en test."""
    required = {*FEATURE_COLUMNS, TARGET_COLUMN, "student_id"}
    if not required.issubset(df.columns):
        raise ValueError("Colonnes manquantes dans le jeu de données.")
    if df[list(required)].isna().any().any() or df["student_id"].nunique() < 8:
        raise ValueError("Au moins huit étudiants et des données complètes sont nécessaires.")
    if not df[TARGET_COLUMN].isin([0, 1]).all():
        raise ValueError("La cible doit être binaire.")
    if not df[FEATURE_COLUMNS].apply(lambda col: col.map(isfinite)).all().all():
        raise ValueError("Les variables doivent être numériques et finies.")
    if (
        (df["attempts_count"] < 0).any()
        or (df["days_since_last"] < 0).any()
        or not df["prev_success_rate"].between(0, 1).all()
        or not df["difficulty_code"].isin([0, 1, 2]).all()
    ):
        raise ValueError("Variables hors des domaines attendus.")

    splitter = GroupShuffleSplit(n_splits=1, test_size=0.25, random_state=seed)
    train_idx, test_idx = next(splitter.split(df, groups=df["student_id"]))
    train, test = df.iloc[train_idx], df.iloc[test_idx]
    if train[TARGET_COLUMN].nunique() != 2 or test[TARGET_COLUMN].nunique() != 2:
        raise ValueError("Les deux classes doivent être présentes dans les deux groupes.")
    return train, test


class MasteryPredictor:
    def __init__(self, random_state: int = 42) -> None:
        self.random_state = random_state
        self.model: Pipeline | None = None
        self.rf_feature_importances: dict[str, float] = {}
        self.confusions: dict[str, list[list[int]]] = {}
        self.split_summary: dict[str, int] = {}

    def evaluate_models(self, df: pd.DataFrame) -> list[ModelBenchmark]:
        self.model = None
        self.rf_feature_importances = {}
        self.confusions = {}
        train, test = split_students(df, self.random_state)
        x_train, y_train = train[FEATURE_COLUMNS], train[TARGET_COLUMN]
        x_test, y_test = test[FEATURE_COLUMNS], test[TARGET_COLUMN]
        self.split_summary = {
            "train_students": train["student_id"].nunique(),
            "test_students": test["student_id"].nunique(),
            "train_rows": len(train),
            "test_rows": len(test),
        }

        def measure(name, probabilities, predictions, cv=None):
            self.confusions[name] = confusion_matrix(y_test, predictions, labels=[0, 1]).tolist()
            return ModelBenchmark(
                name, round(float(accuracy_score(y_test, predictions)), 4),
                round(float(f1_score(y_test, predictions, zero_division=0)), 4),
                round(float(roc_auc_score(y_test, probabilities)), 4),
                round(float(brier_score_loss(y_test, probabilities)), 4),
                round(float(cv.mean()), 4) if cv is not None else None,
                round(float(cv.std()), 4) if cv is not None else None,
            )

        baseline = x_test["prev_success_rate"].to_numpy()
        results = [measure("Baseline (règle taux >= 50%)", baseline, (baseline >= 0.5).astype(int))]
        models = {
            "LogisticRegression": Pipeline([
                ("scaler", StandardScaler()),
                ("clf", LogisticRegression(random_state=self.random_state)),
            ]),
            "RandomForest": RandomForestClassifier(
                n_estimators=100, max_depth=6, random_state=self.random_state,
            ),
        }
        # La validation croisée n'utilise que les étudiants d'entraînement.
        folds = StratifiedGroupKFold(n_splits=3, shuffle=True, random_state=self.random_state)
        for name, estimator in models.items():
            cv = cross_val_score(
                estimator, x_train, y_train, groups=train["student_id"],
                cv=folds, scoring="roc_auc", error_score="raise",
            )
            estimator.fit(x_train, y_train)
            probabilities = estimator.predict_proba(x_test)[:, 1]
            results.append(measure(name, probabilities, estimator.predict(x_test), cv))
            if name == "RandomForest":
                self.rf_feature_importances = {
                    FEATURE_LABELS[col]: round(float(value), 4)
                    for col, value in zip(FEATURE_COLUMNS, estimator.feature_importances_, strict=True)
                }
            else:
                # Choix fixé avant le test, pas en fonction du score obtenu.
                self.model = estimator
        return results

    def get_feature_importances(self) -> pd.DataFrame:
        return pd.DataFrame(
            [{"Variable": name, "Importance": value} for name, value in
             sorted(self.rf_feature_importances.items(), key=lambda item: -item[1])],
            columns=["Variable", "Importance"],
        )

    def get_logistic_coefficients(self) -> pd.DataFrame:
        if self.model is None:
            return pd.DataFrame(columns=["Variable", "Coefficient"])
        coefficients = self.model.named_steps["clf"].coef_[0]
        return pd.DataFrame({
            "Variable": [FEATURE_LABELS[col] for col in FEATURE_COLUMNS],
            "Coefficient": coefficients,
        })

    def predict_success_probability(
        self, attempts_count: int, prev_success_rate: float,
        days_since_last: float, difficulty_code: int = 1,
    ) -> float:
        if self.model is None:
            raise ValueError("Entraînez d'abord le modèle.")
        if (
            not all(isfinite(v) for v in (attempts_count, prev_success_rate, days_since_last))
            or attempts_count < 0 or not 0 <= prev_success_rate <= 1
            or days_since_last < 0 or difficulty_code not in (0, 1, 2)
        ):
            raise ValueError("Variables hors des domaines attendus.")
        sample = pd.DataFrame(
            [[attempts_count, prev_success_rate, days_since_last, difficulty_code]],
            columns=FEATURE_COLUMNS,
        )
        return round(float(self.model.predict_proba(sample)[0, 1]), 4)
