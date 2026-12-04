from pathlib import Path

import pytest

from src.repository.attempt_repository import AttemptRepository
from src.repository.database import Database
from src.repository.document_repository import DocumentRepository
from src.repository.quiz_repository import QuizRepository
from src.services.content_service import ContentService
from src.services.document_service import DocumentService
from src.services.llm_service import MockLLMProvider
from src.services.quiz_service import QuizService


def _setup_quiz(tmp_path: Path):
    db = Database(tmp_path / "studymate.db")
    db.initialize()
    doc_repo = DocumentRepository(db)
    quiz_repo = QuizRepository(db)
    attempt_repo = AttemptRepository(db)

    doc_service = DocumentService(upload_dir=tmp_path / "uploads")
    saved = doc_service.save_uploaded_bytes(
        "stats.md",
        (
            b"# Regression lineaire\n"
            b"La regression lineaire modelise une relation lineaire entre variables explicatives et cible.\n\n"
            b"# Evaluation\n"
            b"La RMSE et le R2 mesurent la qualite d'ajustement d'un modele de regression.\n"
        ),
    )
    extracted = doc_service.extract_document(saved, display_name="stats.md")
    content_service = ContentService()
    sections = content_service.build_sections(extracted)
    topics = content_service.extract_initial_topics(sections)
    doc_id = doc_repo.save_processed_document(extracted, sections, topics)

    quiz_service = QuizService(MockLLMProvider(), doc_repo, quiz_repo, attempt_repo)
    gen = quiz_service.generate_and_save_quiz(document_id=doc_id, num_questions=4)
    return db, quiz_service, quiz_repo, attempt_repo, doc_id, gen.quiz_id


def test_submit_attempt_calculates_score_and_persists_details(tmp_path: Path) -> None:
    db, quiz_service, quiz_repo, attempt_repo, doc_id, quiz_id = _setup_quiz(tmp_path)
    questions = quiz_repo.get_quiz_questions(quiz_id)

    answers = {
        questions[0].id: questions[0].correct_answer,
        questions[1].id: questions[1].correct_answer,
        questions[2].id: questions[2].correct_answer,
        questions[3].id: next(c for c in questions[3].choices if c != questions[3].correct_answer),
    }

    result = quiz_service.submit_attempt(
        quiz_id=quiz_id,
        answers_by_question_id=answers,
        duration_seconds=42.6,
    )

    assert result.attempt_id > 0
    assert result.total_questions == 4
    assert result.correct_answers == 3
    assert result.score == 75.0
    assert result.duration_seconds == 42.6
    assert len(result.details) == 4
    assert result.details[3].is_correct is False

    attempts = attempt_repo.list_attempts(document_id=doc_id)
    assert len(attempts) == 1
    assert attempts[0].score == 75.0
    assert attempts[0].correct_answers == 3

    saved_details = attempt_repo.get_attempt_details(result.attempt_id)
    assert len(saved_details) == 4

    with db.connect() as conn:
        stats_rows = conn.execute(
            "SELECT topic_name, attempts_count, correct_count, success_rate FROM topic_stats"
        ).fetchall()
    assert sum(row["attempts_count"] for row in stats_rows) == 4
    assert sum(row["correct_count"] for row in stats_rows) == 3


def test_submit_attempt_rejects_incomplete_answers(tmp_path: Path) -> None:
    _, quiz_service, quiz_repo, _, _, quiz_id = _setup_quiz(tmp_path)
    questions = quiz_repo.get_quiz_questions(quiz_id)

    with pytest.raises(ValueError, match="répondre à toutes les questions"):
        quiz_service.submit_attempt(
            quiz_id=quiz_id,
            answers_by_question_id={questions[0].id: questions[0].correct_answer},
        )


def test_recent_attempts_limit(tmp_path: Path) -> None:
    _, service, quiz_repo, attempts, doc_id, quiz_id = _setup_quiz(tmp_path)
    questions = quiz_repo.get_quiz_questions(quiz_id)
    answers = {question.id: question.correct_answer for question in questions}
    for _ in range(6):
        service.submit_attempt(quiz_id, answers)
    all_attempts = attempts.list_attempts(document_id=doc_id)
    assert len(all_attempts) == 6
    assert attempts.list_attempts(document_id=doc_id, limit=4) == all_attempts[:4]
    assert attempts.list_attempts(limit=0) == []
