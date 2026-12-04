from datetime import date, timedelta

import pytest

from src.models.schemas import TopicStatsSchema
from src.repository.notebook_repository import Mistake
from src.repository.quiz_repository import StoredQuestion
from src.services.flashcard_review import CardReview
from src.services.revision_session import build_revision_session


TODAY = date(2026, 1, 1)


def card(identifier, topic_id=None):
    return ("Python", StoredQuestion(
        id=identifier, quiz_id=1, topic_id=topic_id, topic_name="Listes",
        section_id=None, statement=f"Question {identifier} ?", question_type="qcm",
        choices=["A", "B"], correct_answer="A", explanation="Explication",
        source_excerpt=None, difficulty="moyen",
    ))


def mistake(identifier, count=1, resolved=False):
    return Mistake(
        question_id=identifier, quiz_id=1, document_id=1, document_name="Python",
        topic_name="Listes", statement="Question ?", student_answer="B",
        correct_answer="A", explanation="Explication", source_excerpt=None,
        error_count=count, resolved=resolved,
    )


def test_priorities_and_budget():
    cards = [card(i) for i in range(1, 10)]
    reviews = {3: CardReview(due_date=TODAY - timedelta(days=2))}
    steps = build_revision_session(5, cards, [mistake(8, 3), mistake(9)], reviews, [], TODAY)
    assert [step.question.id for step in steps[:3]] == [8, 9, 3]
    assert sum(step.minutes for step in steps) <= 5
    assert len(steps) == 5


def test_fragile_topic_and_future_cards():
    topic = TopicStatsSchema(topic_id=1, topic_name="Listes", attempts_count=5,
                             correct_count=2, success_rate=0.4)
    reviews = {2: CardReview(due_date=TODAY + timedelta(days=5))}
    steps = build_revision_session(10, [card(1), card(2), card(3, 1)], [], reviews, [topic], TODAY)
    assert [step.question.id for step in steps] == [3, 1]


def test_no_duplicate_and_resolved_error_not_prioritized():
    steps = build_revision_session(5, [card(1), card(2), card(2)],
                                   [mistake(2, resolved=True)], {}, [], TODAY)
    assert [step.question.id for step in steps] == [1, 2]


def test_empty_and_invalid_duration():
    assert build_revision_session(20, [], [], {}, [], TODAY) == []
    with pytest.raises(ValueError):
        build_revision_session(7, [], [], {}, [], TODAY)
