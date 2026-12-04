"""Les notes personnelles et les erreurs réellement rencontrées en quiz."""
from dataclasses import dataclass

from src.repository.database import Database


@dataclass(frozen=True)
class Mistake:
    question_id: int
    quiz_id: int
    document_id: int
    document_name: str
    topic_name: str
    statement: str
    student_answer: str
    correct_answer: str
    explanation: str
    source_excerpt: str | None
    error_count: int
    resolved: bool


class NotebookRepository:
    def __init__(self, db: Database) -> None:
        self.db = db

    def list_mistakes(self, document_id: int | None = None) -> list[Mistake]:
        # La dernière réponse détermine si l'erreur a été corrigée depuis.
        # On conserve la dernière mauvaise réponse pour pouvoir la comparer.
        query = """
            WITH history AS (
                SELECT question_id, MAX(id) AS latest_id,
                    MAX(CASE WHEN is_correct = 0 THEN id END) AS mistake_id,
                    SUM(CASE WHEN is_correct = 0 THEN 1 ELSE 0 END) AS error_count
                FROM answers
                GROUP BY question_id
                HAVING SUM(CASE WHEN is_correct = 0 THEN 1 ELSE 0 END) > 0
            )
            SELECT q.id AS question_id, q.quiz_id, d.id AS document_id,
                d.name AS document_name, COALESCE(t.name, 'Général') AS topic_name,
                q.statement, wrong.student_answer, q.correct_answer,
                q.explanation, q.source_excerpt, history.error_count,
                latest.is_correct AS resolved
            FROM history
            JOIN questions q ON q.id = history.question_id
            JOIN quizzes z ON z.id = q.quiz_id
            JOIN documents d ON d.id = z.document_id
            LEFT JOIN topics t ON t.id = q.topic_id
            JOIN answers wrong ON wrong.id = history.mistake_id
            JOIN answers latest ON latest.id = history.latest_id
        """
        params = ()
        if document_id is not None:
            query += " WHERE d.id = ?"
            params = (document_id,)
        query += " ORDER BY resolved ASC, history.error_count DESC, history.latest_id DESC"
        with self.db.connect() as conn:
            rows = conn.execute(query, params).fetchall()
        return [
            Mistake(**{**dict(row), "resolved": bool(row["resolved"])})
            for row in rows
        ]

    def get_note(self, section_id: int) -> str:
        with self.db.connect() as conn:
            row = conn.execute(
                "SELECT content FROM section_notes WHERE section_id = ?", (section_id,)
            ).fetchone()
        return row["content"] if row else ""

    def save_note(self, section_id: int, content: str) -> None:
        content = content.strip()
        if len(content) > 4000:
            raise ValueError("Une annotation ne doit pas dépasser 4000 caractères.")
        with self.db.connect() as conn:
            if not content:
                conn.execute("DELETE FROM section_notes WHERE section_id = ?", (section_id,))
                return
            conn.execute(
                """
                INSERT INTO section_notes(section_id, content) VALUES (?, ?)
                ON CONFLICT(section_id) DO UPDATE SET
                    content = excluded.content, updated_at = CURRENT_TIMESTAMP
                """,
                (section_id, content),
            )
