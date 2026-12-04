"""Banc d'essai sur profils simulés : python -m scripts.evaluate_ml."""
from dataclasses import asdict

import pandas as pd

from src.ml.model import MasteryPredictor
from src.ml.simulator import generate_training_dataset


def main() -> None:
    dataset = generate_training_dataset(n_students=40, n_topics=6, n_sessions=20, seed=42)
    predictor = MasteryPredictor(random_state=42)
    results = predictor.evaluate_models(dataset)
    print("Données simulées uniquement")
    print(predictor.split_summary)
    print(pd.DataFrame([asdict(item) for item in results]).to_string(index=False))
    print("Coefficients standardisés :")
    print(predictor.get_logistic_coefficients().to_string(index=False))


if __name__ == "__main__":
    main()
