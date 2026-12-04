"""Petit banc d'essai reproductible de la recherche, sans clé API.

Exécution : python -m scripts.evaluate_retrieval
"""
from src.models.schemas import SectionSchema
from src.services.retrieval_service import RetrievalService


COURSE = [
    ("Régression linéaire", "La régression linéaire prédit une valeur continue. La RMSE mesure les écarts de prédiction."),
    ("Classification", "La classification prédit une classe. Le rappel mesure la proportion de vrais positifs détectés."),
    ("K-means", "K-means regroupe les observations en clusters en minimisant la dispersion autour des centroïdes."),
    ("Normalisation", "La standardisation centre les variables et réduit leur variance à un écart-type unitaire."),
    ("Forêt aléatoire", "Une forêt aléatoire combine des arbres de décision entraînés sur différents échantillons."),
    ("Descente de gradient", "La descente de gradient minimise une fonction de perte en ajustant les paramètres."),
]

# Questions et sections attendues, fixées avant le calcul des métriques.
CASES = [
    ("Comment mesurer la RMSE ?", {1}),
    ("Quelle méthode prédit une classe ?", {2}),
    ("Que sont les centroïdes de K-means ?", {3}),
    ("À quoi sert la standardisation ?", {4}),
    ("Comment une forêt aléatoire combine les arbres ?", {5}),
    ("Comment minimiser la fonction de perte ?", {6}),
    ("Explique la différence entre régression et classification", {1, 2}),
    ("Qui était Napoléon ?", set()),
    ("Comment expliquer les au du ?", set()),
]


def evaluate() -> dict[str, float]:
    sections = [SectionSchema(id=i, document_id=1, order_index=i, title=title, content=content)
                for i, (title, content) in enumerate(COURSE, 1)]
    service = RetrievalService()
    hits, recalls, reciprocal_ranks, rejected = [], [], [], []
    for query, expected in CASES:
        found = list(dict.fromkeys(p.section_id for p in service.search(query, sections, top_k=3)))
        if not expected:
            rejected.append(float(not found))
            continue
        hits.append(float(bool(set(found) & expected)))
        recalls.append(len(set(found) & expected) / len(expected))
        reciprocal_ranks.append(next((1 / rank for rank, identifier in enumerate(found, 1)
                                      if identifier in expected), 0.0))
    return {
        "Hit@3": sum(hits) / len(hits),
        "Recall@3": sum(recalls) / len(recalls),
        "MRR@3": sum(reciprocal_ranks) / len(reciprocal_ranks),
        "Rejet hors sujet": sum(rejected) / len(rejected),
    }


if __name__ == "__main__":
    for name, value in evaluate().items():
        print(f"{name}: {value:.1%}")
