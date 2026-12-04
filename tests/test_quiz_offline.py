from src.repository.quiz_repository import StoredQuestion
from src.services.quiz_service import QuizService

import pytest


class QuizRepositoryStub:
    def get_quiz_questions(self, quiz_id):
        return [
            StoredQuestion(
                id=1, quiz_id=quiz_id, topic_id=None, topic_name="Python", section_id=None,
                statement="Une liste est-elle mutable ?", question_type="vrai_faux",
                choices=["Vrai", "Faux"], correct_answer="Vrai", explanation="Elle est modifiable.",
                source_excerpt=None, difficulty="facile",
            )
        ]


class AttemptRepositoryStub:
    def save_attempt(self, **kwargs):
        self.saved = kwargs
        return 42


def test_correction_without_llm():
    repository = AttemptRepositoryStub()
    service = QuizService(None, None, QuizRepositoryStub(), repository)
    result = service.submit_attempt(1, {1: "Vrai"}, 10)
    assert result.score == 100
    assert repository.saved["answers"] == [(1, "Vrai", True)]


@pytest.mark.parametrize("answers", [{}, {1: "Invalide"}])
def test_rejects_incomplete_or_invalid_answers(answers):
    service = QuizService(None, None, QuizRepositoryStub(), AttemptRepositoryStub())
    with pytest.raises(ValueError):
        service.submit_attempt(1, answers)
