from datetime import UTC, datetime, timedelta
from pathlib import Path

from src.models.schemas import TopicStatsSchema
from src.repository.attempt_repository import AttemptRepository
from src.repository.database import Database
from src.repository.document_repository import DocumentRepository
from src.repository.quiz_repository import QuizRepository
from src.services.analytics_service import AnalyticsService
from src.services.content_service import ContentService
from src.services.document_service import DocumentService
from src.services.llm_service import MockLLMProvider
from src.services.quiz_service import QuizService
from src.services.recommendation_service import RecommendationService


def test_analytics_overview_and_dataframes(tmp_path: Path) -> None:
    db = Database(tmp_path / "studymate.db")
    db.initialize()
    doc_repo = DocumentRepository(db)
    quiz_repo = QuizRepository(db)
    attempt_repo = AttemptRepository(db)

    doc_service = DocumentService(upload_dir=tmp_path / "uploads")
    saved = doc_service.save_uploaded_bytes(
        "ia.md",
        (
            b"# Arbres de decision\n"
            b"Un arbre de decision partitionne l'espace des caracteristiques selon un critere d'impurete.\n\n"
            b"# Forets aleatoires\n"
            b"Une foret aleatoire combine plusieurs arbres entraines sur des sous-echantillons bootstrap.\n"
        ),
    )
    extracted = doc_service.extract_document(saved, display_name="ia.md")
    content_service = ContentService()
    sections = content_service.build_sections(extracted)
    topics = content_service.extract_initial_topics(sections)
    doc_id = doc_repo.save_processed_document(extracted, sections, topics)

    quiz_service = QuizService(MockLLMProvider(), doc_repo, quiz_repo, attempt_repo)
    gen = quiz_service.generate_and_save_quiz(document_id=doc_id, num_questions=4)
    questions = quiz_repo.get_quiz_questions(gen.quiz_id)

    answers = {
        questions[0].id: questions[0].correct_answer,
        questions[1].id: next(c for c in questions[1].choices if c != questions[1].correct_answer),
        questions[2].id: questions[2].correct_answer,
        questions[3].id: next(c for c in questions[3].choices if c != questions[3].correct_answer),
    }
    quiz_service.submit_attempt(gen.quiz_id, answers, duration_seconds=30.0)

    analytics = AnalyticsService(db=db)
    overview = analytics.get_overview(document_id=doc_id)
    history_df = analytics.get_score_history_df(document_id=doc_id)
    topics_df = analytics.get_topic_stats_df(document_id=doc_id)

    assert overview.attempts_count == 1
    assert overview.average_score == 50.0
    assert overview.total_answers == 4
    assert len(history_df) == 1
    assert len(topics_df) == 2
    assert set(topics_df["Confiance"]) == {"Faible"}


def test_recommendation_ranking_and_adaptive_difficulty() -> None:
    now = datetime.now(UTC)
    recommender = RecommendationService()

    stats = [
        TopicStatsSchema(
            topic_id=1,
            topic_name="Notion maîtrisée récente",
            attempts_count=6,
            correct_count=6,
            success_rate=1.0,
            last_activity=now - timedelta(hours=2),
            status="plutot_maitrisee",
        ),
        TopicStatsSchema(
            topic_id=2,
            topic_name="Notion en difficulté",
            attempts_count=5,
            correct_count=1,
            success_rate=0.2,
            last_activity=now - timedelta(days=5),
            status="a_revoir",
        ),
        TopicStatsSchema(
            topic_id=3,
            topic_name="Notion jamais testée",
            attempts_count=0,
            correct_count=0,
            success_rate=0.0,
            last_activity=None,
            status="non_evaluee",
        ),
    ]

    recs = recommender.recommend_next_revisions(
        topic_stats=stats,
        section_id_by_topic={1: 10, 2: 11, 3: 12},
        top_k=3,
        now=now,
    )

    assert [r.topic_name for r in recs] == [
        "Notion jamais testée",
        "Notion en difficulté",
        "Notion maîtrisée récente",
    ]
    assert recs[1].suggested_difficulty == "facile"
    assert recs[2].suggested_difficulty == "difficile"
    assert recs[1].section_id == 11
