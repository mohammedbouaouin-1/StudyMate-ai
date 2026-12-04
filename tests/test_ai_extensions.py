from datetime import UTC, datetime, timedelta

from src.ml.model import MasteryPredictor
from src.ml.simulator import generate_training_dataset
from src.models.schemas import SectionSchema, TopicStatsSchema
from src.services.llm_service import MockLLMProvider
from src.services.retrieval_service import RetrievalService
from src.services.spaced_repetition import SpacedRepetitionService


def test_retrieval_service_ranks_most_relevant_section_first() -> None:
    sections = [
        SectionSchema(
            id=1,
            document_id=1,
            title="Régression linéaire",
            content="La régression linéaire ajuste une droite entre variables explicatives et cible.",
            order_index=1,
        ),
        SectionSchema(
            id=2,
            document_id=1,
            title="Sur-apprentissage et généralisation",
            content="Le sur-apprentissage survient quand un modèle mémorise le bruit d'entraînement. La validation croisée k-fold permet d'évaluer la généralisation.",
            order_index=2,
        ),
        SectionSchema(
            id=3,
            document_id=1,
            title="Clustering k-means",
            content="L'algorithme k-means partitionne des données non étiquetées en k groupes.",
            order_index=3,
        ),
    ]

    retriever = RetrievalService()
    results = retriever.search("Qu'est-ce que le sur-apprentissage et validation croisée ?", sections, top_k=2)

    assert len(results) == 1
    assert all(passage.score > 0 for passage in results)
    assert results[0].section_id == 2
    assert results[0].score > results[1].score


def test_mock_llm_summary_and_rag_answer() -> None:
    provider = MockLLMProvider()

    summary = provider.generate_summary(
        title="Sur-apprentissage",
        context="Le sur-apprentissage réduit la capacité de généralisation sur de nouvelles données.",
    )
    assert summary.title
    assert len(summary.key_points) >= 2
    assert len(summary.definitions) >= 1

    rag = provider.answer_question(
        question="Pourquoi éviter le sur-apprentissage ?",
        passages=[("Sur-apprentissage", "Il dégrade la généralisation sur les données de test.")],
    )
    assert rag.grounded is True
    assert "Sur-apprentissage" in rag.citations
    assert len(rag.answer) > 10


def test_spaced_repetition_schedule_orders_urgent_and_tracks_intervals() -> None:
    now = datetime(2026, 12, 3, 12, 0, tzinfo=UTC)
    service = SpacedRepetitionService(max_interval_days=30)

    stats = [
        TopicStatsSchema(
            topic_id=1,
            topic_name="Notion maîtrisée",
            attempts_count=9,
            correct_count=9,
            success_rate=1.0,
            last_activity=now - timedelta(days=1),
            status="plutot_maitrisee",
        ),
        TopicStatsSchema(
            topic_id=2,
            topic_name="Notion en retard",
            attempts_count=4,
            correct_count=1,
            success_rate=0.25,
            last_activity=now - timedelta(days=4),
            status="a_revoir",
        ),
        TopicStatsSchema(
            topic_id=3,
            topic_name="Notion jamais vue",
            attempts_count=0,
            correct_count=0,
            success_rate=0.0,
            last_activity=None,
            status="non_evaluee",
        ),
    ]

    schedule = service.build_schedule(stats, now=now)

    assert [item.topic_name for item in schedule] == [
        "Notion en retard",
        "Notion jamais vue",
        "Notion maîtrisée",
    ]
    assert "En retard" in schedule[0].due_label
    assert schedule[1].due_label == "Jamais révisée"
    assert schedule[2].interval_days > schedule[0].interval_days


def test_mastery_predictor_exposes_feature_importances() -> None:
    dataset = generate_training_dataset(n_students=25, n_topics=5, n_sessions=15, seed=42)
    predictor = MasteryPredictor(random_state=42)
    predictor.evaluate_models(dataset)

    imp_df = predictor.get_feature_importances()
    assert list(imp_df.columns) == ["Variable", "Importance"]
    assert len(imp_df) == 4
    assert abs(float(imp_df["Importance"].sum()) - 1.0) < 0.02
