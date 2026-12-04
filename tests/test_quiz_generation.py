from pathlib import Path

import pytest
from pydantic import ValidationError

from src.config import Settings
from src.models.schemas import GeneratedQuestion, GeneratedQuizPayload
from src.repository.database import Database
from src.repository.document_repository import DocumentRepository
from src.repository.quiz_repository import QuizRepository
from src.services.content_service import ContentService
from src.services.document_service import DocumentService
from src.services.llm_service import (
    PROMPT_VERSION,
    GeminiLLMProvider,
    LLMConfigurationError,
    MockLLMProvider,
    build_quiz_prompt,
    create_llm_provider,
)
from src.services.quiz_service import QuizService


class _DriftingTopicLLMProvider(MockLLMProvider):
    """Simule un LLM qui retourne un doublon et une notion hors référentiel."""

    model_name = "test-drift-llm"

    def generate_quiz(
        self, context, topics, num_questions=5, difficulty="moyen", question_type="qcm"
    ) -> GeneratedQuizPayload:
        q1 = GeneratedQuestion(
            statement="Qu'est-ce que la rétropropagation ?",
            question_type="qcm",
            choices=["Calcul du gradient", "Tri de données", "Compression", "Chiffrement"],
            correct_answer="Calcul du gradient",
            explanation="Elle propage l'erreur pour ajuster les poids.",
            topic_name="Notion inventée hors liste",
            difficulty=difficulty,
        )
        # Doublon volontaire pour vérifier le filtrage
        q_dup = q1.model_copy()
        return GeneratedQuizPayload(questions=[q1, q_dup])


def _seed_sample_document(tmp_path: Path) -> tuple[DocumentRepository, QuizRepository, int]:
    db = Database(tmp_path / "studymate.db")
    db.initialize()
    doc_repo = DocumentRepository(db)
    quiz_repo = QuizRepository(db)

    doc_service = DocumentService(upload_dir=tmp_path / "uploads")
    saved = doc_service.save_uploaded_bytes(
        "ml.md",
        (
            b"# Reseaux de neurones\n"
            b"Un reseau de neurones est compose de couches connectees pour apprendre des representations.\n\n"
            b"# Descente de gradient\n"
            b"La descente de gradient met a jour les parametres en minimisant la fonction de perte.\n"
        ),
    )
    extracted = doc_service.extract_document(saved, display_name="ml.md")
    content_service = ContentService()
    sections = content_service.build_sections(extracted)
    topics = content_service.extract_initial_topics(sections)
    doc_id = doc_repo.save_processed_document(extracted, sections, topics)
    return doc_repo, quiz_repo, doc_id


def test_generated_question_rejects_invalid_correct_answer() -> None:
    with pytest.raises(ValidationError):
        GeneratedQuestion(
            statement="Quelle est la capitale de la France ?",
            choices=["Paris", "Lyon", "Marseille"],
            correct_answer="Bordeaux",
            explanation="Paris est la capitale de la France.",
            topic_name="Géographie",
        )


def test_build_quiz_prompt_includes_topics_and_rules() -> None:
    prompt = build_quiz_prompt(
        context="Le théorème de Bayes relie les probabilités conditionnelles.",
        topics=["Probabilités", "Théorème de Bayes"],
        num_questions=3,
        difficulty="difficile",
        question_type="qcm",
    )
    assert "Probabilités" in prompt
    assert "Théorème de Bayes" in prompt
    assert "exactement 3 questions" in prompt
    assert "difficile" in prompt


def test_gemini_provider_rejects_missing_api_key() -> None:
    with pytest.raises(LLMConfigurationError):
        GeminiLLMProvider(api_key="")

    with pytest.raises(LLMConfigurationError):
        GeminiLLMProvider(api_key="your_gemini_api_key_here")


def test_create_llm_provider_factory() -> None:
    mock_settings = Settings(llm_provider="mock")
    assert isinstance(create_llm_provider(mock_settings), MockLLMProvider)

    with pytest.raises(LLMConfigurationError):
        create_llm_provider(Settings(llm_provider="unknown_provider"))


def test_generate_and_save_quiz_persists_questions_and_topics(tmp_path: Path) -> None:
    doc_repo, quiz_repo, doc_id = _seed_sample_document(tmp_path)
    quiz_service = QuizService(MockLLMProvider(), doc_repo, quiz_repo)

    result = quiz_service.generate_and_save_quiz(
        document_id=doc_id,
        num_questions=4,
        difficulty="facile",
        question_type="vrai_faux",
    )

    assert result.quiz_id > 0
    assert len(result.questions) == 4
    assert result.model_name == "mock-v1"

    stored_quizzes = quiz_repo.list_quizzes_for_document(doc_id)
    assert len(stored_quizzes) == 1
    assert stored_quizzes[0].prompt_version == PROMPT_VERSION

    stored_questions = quiz_repo.get_quiz_questions(result.quiz_id)
    assert len(stored_questions) == 4
    assert all(q.topic_id is not None for q in stored_questions)
    assert all(q.question_type == "vrai_faux" for q in stored_questions)


def test_post_validation_rejects_unknown_topics(tmp_path: Path) -> None:
    doc_repo, quiz_repo, doc_id = _seed_sample_document(tmp_path)
    quiz_service = QuizService(_DriftingTopicLLMProvider(), doc_repo, quiz_repo)

    with pytest.raises(ValueError, match="Aucune question valide"):
        quiz_service.generate_and_save_quiz(document_id=doc_id, num_questions=2)
    assert quiz_repo.list_quizzes_for_document(doc_id) == []


def test_post_validation_rejects_duplicates_and_wrong_choice_count():
    valid = GeneratedQuestion(
        statement="Que calcule la descente de gradient ?",
        choices=["A", "B", "C", "D"], correct_answer="A",
        explanation="Explication valide.", topic_name="Gradient",
    )
    duplicate = valid.model_copy(update={"statement": "Que calcule la descente de gradient? "})
    invalid = valid.model_copy(update={"statement": "Autre question ?", "choices": ["A", "B"]})
    result = QuizService._post_validate_questions([valid, duplicate, invalid], ["Gradient"], "qcm")
    assert len(result) == 1
    assert set(result[0].choices) == {"A", "B", "C", "D"}
