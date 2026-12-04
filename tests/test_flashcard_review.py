from datetime import date, timedelta

import pytest

from src.repository.database import Database
from src.repository.flashcard_repository import FlashcardRepository
from src.services.flashcard_review import CardReview, review_card


TODAY = date(2026, 1, 1)


def test_success_increases_interval():
    first = review_card(CardReview(), 5, TODAY)
    second = review_card(first, 5, first.due_date)
    third = review_card(second, 5, second.due_date)
    assert (first.interval_days, second.interval_days) == (1, 6)
    assert third.interval_days > second.interval_days
    assert third.due_date == second.due_date + timedelta(days=third.interval_days)


def test_failure_resets_repetitions():
    previous = CardReview(repetitions=4, interval_days=12, ease_factor=2.5)
    result = review_card(previous, 1, TODAY)
    assert result.repetitions == 0
    assert result.interval_days == 1
    assert result.due_date == TODAY + timedelta(days=1)
    assert result.ease_factor < previous.ease_factor


def test_ease_floor():
    assert review_card(CardReview(ease_factor=1.3), 0, TODAY).ease_factor == 1.3


def test_invalid_quality():
    with pytest.raises(ValueError):
        review_card(CardReview(), 6, TODAY)


def test_persistence_and_cascade(tmp_path):
    db = Database(tmp_path / "test.db")
    db.initialize()
    with db.connect() as conn:
        doc_id = conn.execute("INSERT INTO documents(name, local_path) VALUES ('test', 'test.txt')").lastrowid
        quiz_id = conn.execute(
            "INSERT INTO quizzes(document_id, parameters_json) VALUES (?, '{}')", (doc_id,)
        ).lastrowid
        question_id = conn.execute(
            """INSERT INTO questions(quiz_id, statement, choices_json, correct_answer, explanation)
               VALUES (?, 'Question ?', '["A","B"]', 'A', 'Explication')""", (quiz_id,)
        ).lastrowid
    repository = FlashcardRepository(db)
    first = repository.save_rating(question_id, 5, TODAY)
    second = repository.save_rating(question_id, 5, first.due_date)
    assert FlashcardRepository(db).get_reviews()[question_id] == second
    assert second.interval_days == 6
    with db.connect() as conn:
        conn.execute("DELETE FROM documents WHERE id = ?", (doc_id,))
    assert repository.get_reviews() == {}
