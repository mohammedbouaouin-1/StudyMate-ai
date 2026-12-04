import json
from dataclasses import dataclass

from src.models.schemas import GeneratedQuestion
from src.repository.database import Database


@dataclass(frozen=True)
class StoredQuiz:
    id: int
    document_id: int
    section_id: int | None
    parameters: dict[str, object]
    prompt_version: str
    model_name: str
    created_at: str


@dataclass(frozen=True)
class StoredQuestion:
    id: int
    quiz_id: int
    topic_id: int | None
    topic_name: str
    section_id: int | None
    statement: str
    question_type: str
    choices: list[str]
    correct_answer: str
    explanation: str
    source_excerpt: str | None
    difficulty: str


class QuizRepository:
    def __init__(self, db: Database) -> None:
        self.db = db

    def save_quiz(
        self,
        document_id: int,
        section_id: int | None,
        questions: list[GeneratedQuestion],
        topic_id_by_name: dict[str, int],
        parameters: dict[str, object],
        prompt_version: str,
        model_name: str,
    ) -> int:
        with self.db.connect() as conn:
            cursor = conn.execute(
                """
                INSERT INTO quizzes (
                    document_id, section_id, parameters_json, prompt_version, model_name
                )
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    document_id,
                    section_id,
                    json.dumps(parameters, ensure_ascii=False),
                    prompt_version,
                    model_name,
                ),
            )
            quiz_id = int(cursor.lastrowid)

            for question in questions:
                topic_id = topic_id_by_name.get(question.topic_name.casefold())
                conn.execute(
                    """
                    INSERT INTO questions (
                        quiz_id, topic_id, section_id, statement, question_type,
                        choices_json, correct_answer, explanation, source_excerpt, difficulty
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        quiz_id,
                        topic_id,
                        section_id,
                        question.statement,
                        question.question_type,
                        json.dumps(question.choices, ensure_ascii=False),
                        question.correct_answer,
                        question.explanation,
                        question.source_excerpt,
                        question.difficulty,
                    ),
                )

            return quiz_id

    def list_quizzes_for_document(self, document_id: int) -> list[StoredQuiz]:
        with self.db.connect() as conn:
            rows = conn.execute(
                """
                SELECT id, document_id, section_id, parameters_json,
                       prompt_version, model_name, created_at
                FROM quizzes
                WHERE document_id = ?
                ORDER BY id DESC
                """,
                (document_id,),
            ).fetchall()

        return [
            StoredQuiz(
                id=row["id"],
                document_id=row["document_id"],
                section_id=row["section_id"],
                parameters=json.loads(row["parameters_json"]),
                prompt_version=row["prompt_version"],
                model_name=row["model_name"],
                created_at=row["created_at"],
            )
            for row in rows
        ]

    def get_quiz_questions(self, quiz_id: int) -> list[StoredQuestion]:
        with self.db.connect() as conn:
            rows = conn.execute(
                """
                SELECT q.id, q.quiz_id, q.topic_id, COALESCE(t.name, 'Général') AS topic_name,
                       q.section_id, q.statement, q.question_type, q.choices_json,
                       q.correct_answer, q.explanation, q.source_excerpt, q.difficulty
                FROM questions q
                LEFT JOIN topics t ON t.id = q.topic_id
                WHERE q.quiz_id = ?
                ORDER BY q.id ASC
                """,
                (quiz_id,),
            ).fetchall()

        return [
            StoredQuestion(
                id=row["id"],
                quiz_id=row["quiz_id"],
                topic_id=row["topic_id"],
                topic_name=row["topic_name"],
                section_id=row["section_id"],
                statement=row["statement"],
                question_type=row["question_type"],
                choices=json.loads(row["choices_json"]),
                correct_answer=row["correct_answer"],
                explanation=row["explanation"],
                source_excerpt=row["source_excerpt"],
                difficulty=row["difficulty"],
            )
            for row in rows
        ]

    def get_flashcards_for_document(self, document_id: int) -> list[StoredQuestion]:
        """Conserve la première version de chaque fiche pour garder son historique."""
        cards = []
        seen = set()
        for quiz in reversed(self.list_quizzes_for_document(document_id)):
            for question in self.get_quiz_questions(quiz.id):
                signature = (question.topic_name.casefold(), question.statement.strip().casefold())
                if signature not in seen:
                    cards.append(question)
                    seen.add(signature)
        return cards
