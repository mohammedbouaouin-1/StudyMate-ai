import random
from dataclasses import dataclass

from src.models.schemas import DifficultyLevel, GeneratedQuestion, QuestionType
from src.repository.attempt_repository import AttemptRepository, StoredAnswerDetail
from src.repository.document_repository import DocumentRepository
from src.repository.quiz_repository import QuizRepository
from src.services.context_selection import select_course_context
from src.services.llm_service import BaseLLMProvider
from src.services.retrieval_service import RetrievalService, tokenize
from src.services.source_validation import verified_excerpt


@dataclass(frozen=True)
class QuizGenerationResult:
    quiz_id: int
    questions: list[GeneratedQuestion]
    model_name: str
    prompt_version: str


@dataclass(frozen=True)
class AttemptCorrectionResult:
    attempt_id: int
    quiz_id: int
    total_questions: int
    correct_answers: int
    score: float
    duration_seconds: float | None
    details: list[StoredAnswerDetail]


class QuizService:
    def __init__(
        self,
        llm_provider: BaseLLMProvider | None,
        doc_repo: DocumentRepository,
        quiz_repo: QuizRepository,
        attempt_repo: AttemptRepository | None = None,
        retrieval_service: RetrievalService | None = None,
    ) -> None:
        self.llm_provider = llm_provider
        self.doc_repo = doc_repo
        self.quiz_repo = quiz_repo
        self.attempt_repo = attempt_repo
        self.retrieval_service = retrieval_service or RetrievalService()

    def generate_and_save_quiz(
        self,
        document_id: int,
        section_id: int | None = None,
        num_questions: int = 5,
        difficulty: DifficultyLevel = "moyen",
        question_type: QuestionType = "qcm",
        focus_query: str | None = None,
    ) -> QuizGenerationResult:
        if self.llm_provider is None:
            raise ValueError("Un fournisseur IA est nécessaire pour générer un quiz.")
        if not 1 <= num_questions <= 20:
            raise ValueError("Choisissez entre 1 et 20 questions.")
        focus_query = (focus_query or "").strip()
        sections = self.doc_repo.get_sections(document_id)
        if not sections:
            raise ValueError("Ce document ne contient aucune section exploitable.")

        max_chars = getattr(self.llm_provider, "max_context_chars", 12000)
        if section_id is not None:
            sections = [sec for sec in sections if sec.id == section_id]
            if not sections:
                raise ValueError(f"Section introuvable (id={section_id}).")

        if focus_query:
            passages = self.retrieval_service.search(focus_query, sections, top_k=4)
            if not passages:
                raise ValueError("Aucun passage ne correspond à cette notion.")
            sections_by_id = {section.id: section for section in sections}
            context_sections = []
            for passage in passages:
                section = sections_by_id[passage.section_id]
                context_sections.append(section.model_copy(update={"content": passage.content}))
        else:
            context_sections = sections

        context, included_ids = select_course_context(context_sections, max_chars)
        if not context.strip():
            raise ValueError("Le cours ne contient pas de texte exploitable.")
        topics = [
            topic for topic in self.doc_repo.get_topics(document_id)
            if topic.section_id in included_ids or topic.section_id is None
        ]
        if focus_query:
            exact_topics = [topic for topic in topics if topic.name.casefold() == focus_query.casefold()]
            if exact_topics:
                topics = exact_topics
        topic_names = [topic.name for topic in topics]
        topic_id_by_name = {topic.name.casefold(): topic.id for topic in topics if topic.id}

        payload = self.llm_provider.generate_quiz(
            context=context,
            topics=topic_names,
            num_questions=num_questions,
            difficulty=difficulty,
            question_type=question_type,
        )

        validated_questions = self._post_validate_questions(
            questions=payload.questions,
            allowed_topics=topic_names,
            expected_type=question_type,
        )[:num_questions]

        validated_questions = [
            question.model_copy(update={"source_excerpt": verified_excerpt(question.source_excerpt, context)})
            for question in validated_questions
        ]

        parameters: dict[str, object] = {
            "num_questions": len(validated_questions),
            "requested_questions": num_questions,
            "difficulty": difficulty,
            "question_type": question_type,
            "section_id": section_id,
            "focus_query": focus_query or None,
        }

        quiz_id = self.quiz_repo.save_quiz(
            document_id=document_id,
            section_id=section_id,
            questions=validated_questions,
            topic_id_by_name=topic_id_by_name,
            parameters=parameters,
            prompt_version=self.llm_provider.prompt_version,
            model_name=self.llm_provider.model_name,
        )

        return QuizGenerationResult(
            quiz_id=quiz_id,
            questions=validated_questions,
            model_name=self.llm_provider.model_name,
            prompt_version=self.llm_provider.prompt_version,
        )

    def submit_attempt(
        self,
        quiz_id: int,
        answers_by_question_id: dict[int, str],
        duration_seconds: float | None = None,
    ) -> AttemptCorrectionResult:
        if self.attempt_repo is None:
            raise ValueError("AttemptRepository requis pour enregistrer une tentative.")

        questions = self.quiz_repo.get_quiz_questions(quiz_id)
        if not questions:
            raise ValueError(f"Quiz introuvable ou vide (id={quiz_id}).")

        missing = [q.id for q in questions if q.id not in answers_by_question_id]
        if missing:
            raise ValueError("Veuillez répondre à toutes les questions avant de soumettre.")

        records: list[tuple[int, str, bool]] = []
        details: list[StoredAnswerDetail] = []
        correct_count = 0

        for question in questions:
            student_answer = answers_by_question_id[question.id].strip()
            if student_answer not in [choice.strip() for choice in question.choices]:
                raise ValueError("Une réponse ne correspond pas aux choix proposés.")
            is_correct = student_answer == question.correct_answer.strip()
            if is_correct:
                correct_count += 1

            records.append((question.id, student_answer, is_correct))
            details.append(
                StoredAnswerDetail(
                    question_id=question.id,
                    statement=question.statement,
                    topic_name=question.topic_name,
                    student_answer=student_answer,
                    correct_answer=question.correct_answer,
                    is_correct=is_correct,
                    explanation=question.explanation,
                    source_excerpt=question.source_excerpt,
                )
            )

        total = len(questions)
        score = round((correct_count / total) * 100.0, 2)
        clean_duration = round(duration_seconds, 1) if duration_seconds is not None else None

        attempt_id = self.attempt_repo.save_attempt(
            quiz_id=quiz_id,
            score=score,
            duration_seconds=clean_duration,
            answers=records,
        )

        return AttemptCorrectionResult(
            attempt_id=attempt_id,
            quiz_id=quiz_id,
            total_questions=total,
            correct_answers=correct_count,
            score=score,
            duration_seconds=clean_duration,
            details=details,
        )

    @staticmethod
    def _post_validate_questions(
        questions: list[GeneratedQuestion],
        allowed_topics: list[str],
        expected_type: QuestionType,
    ) -> list[GeneratedQuestion]:
        topic_lookup = {name.casefold(): name for name in allowed_topics}
        default_topic = "Notion générale"

        seen_statements: set[str] = set()
        cleaned: list[GeneratedQuestion] = []

        for question in questions:
            statement_key = " ".join(tokenize(question.statement))
            if statement_key in seen_statements:
                continue
            normalized_topic = topic_lookup.get(question.topic_name.strip().casefold())
            if normalized_topic is None:
                if allowed_topics:
                    continue
                normalized_topic = default_topic
            if question.question_type != expected_type:
                continue
            choices = [choice.strip() for choice in question.choices]
            if not all(choices) or len({choice.casefold() for choice in choices}) != len(choices):
                continue
            if expected_type == "qcm":
                if len(choices) != 4:
                    continue
                random.shuffle(choices)
            elif set(choices) != {"Vrai", "Faux"} or len(choices) != 2:
                continue
            if not statement_key:
                continue
            seen_statements.add(statement_key)

            cleaned.append(
                question.model_copy(
                    update={
                        "topic_name": normalized_topic,
                        "question_type": expected_type,
                        "choices": choices,
                        "correct_answer": question.correct_answer.strip(),
                    }
                )
            )

        if not cleaned:
            raise ValueError("Aucune question valide n'a pu être retenue.")
        return cleaned
