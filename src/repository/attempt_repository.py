from dataclasses import dataclass

from src.repository.database import Database


@dataclass(frozen=True)
class StoredAttempt:
    id: int
    quiz_id: int
    document_name: str
    started_at: str
    completed_at: str | None
    score: float
    duration_seconds: float | None
    total_questions: int
    correct_answers: int


@dataclass(frozen=True)
class StoredAnswerDetail:
    question_id: int
    statement: str
    topic_name: str
    student_answer: str
    correct_answer: str
    is_correct: bool
    explanation: str
    source_excerpt: str | None


class AttemptRepository:
    def __init__(self, db: Database) -> None:
        self.db = db

    def save_attempt(
        self,
        quiz_id: int,
        score: float,
        duration_seconds: float | None,
        answers: list[tuple[int, str, bool]],
    ) -> int:
        with self.db.connect() as conn:
            cursor = conn.execute(
                """
                INSERT INTO attempts (quiz_id, completed_at, score, duration_seconds)
                VALUES (?, CURRENT_TIMESTAMP, ?, ?)
                """,
                (quiz_id, score, duration_seconds),
            )
            attempt_id = int(cursor.lastrowid)

            for question_id, student_answer, is_correct in answers:
                conn.execute(
                    """
                    INSERT INTO answers (attempt_id, question_id, student_answer, is_correct)
                    VALUES (?, ?, ?, ?)
                    """,
                    (attempt_id, question_id, student_answer, int(is_correct)),
                )

            return attempt_id

    def count_attempts(self) -> int:
        with self.db.connect() as conn:
            return int(conn.execute("SELECT COUNT(*) FROM attempts").fetchone()[0])

    def list_attempts(self, document_id: int | None = None, limit: int | None = None) -> list[StoredAttempt]:
        base_query = """
            SELECT
                a.id,
                a.quiz_id,
                d.name AS document_name,
                a.started_at,
                a.completed_at,
                a.score,
                a.duration_seconds,
                COUNT(ans.id) AS total_questions,
                COALESCE(SUM(ans.is_correct), 0) AS correct_answers
            FROM attempts a
            JOIN quizzes qz ON qz.id = a.quiz_id
            JOIN documents d ON d.id = qz.document_id
            LEFT JOIN answers ans ON ans.attempt_id = a.id
        """
        params: tuple[object, ...] = ()
        if document_id is not None:
            base_query += " WHERE qz.document_id = ?"
            params = (document_id,)

        base_query += """
            GROUP BY a.id, a.quiz_id, d.name, a.started_at, a.completed_at,
                     a.score, a.duration_seconds
            ORDER BY a.id DESC
        """

        if limit is not None:
            base_query += " LIMIT ?"
            params += (limit,)

        with self.db.connect() as conn:
            rows = conn.execute(base_query, params).fetchall()

        return [
            StoredAttempt(
                id=row["id"],
                quiz_id=row["quiz_id"],
                document_name=row["document_name"],
                started_at=row["started_at"],
                completed_at=row["completed_at"],
                score=float(row["score"]),
                duration_seconds=row["duration_seconds"],
                total_questions=int(row["total_questions"]),
                correct_answers=int(row["correct_answers"]),
            )
            for row in rows
        ]

    def get_attempt_details(self, attempt_id: int) -> list[StoredAnswerDetail]:
        with self.db.connect() as conn:
            rows = conn.execute(
                """
                SELECT
                    q.id AS question_id,
                    q.statement,
                    COALESCE(t.name, 'Général') AS topic_name,
                    ans.student_answer,
                    q.correct_answer,
                    ans.is_correct,
                    q.explanation,
                    q.source_excerpt
                FROM answers ans
                JOIN questions q ON q.id = ans.question_id
                LEFT JOIN topics t ON t.id = q.topic_id
                WHERE ans.attempt_id = ?
                ORDER BY ans.id ASC
                """,
                (attempt_id,),
            ).fetchall()

        return [
            StoredAnswerDetail(
                question_id=row["question_id"],
                statement=row["statement"],
                topic_name=row["topic_name"],
                student_answer=row["student_answer"],
                correct_answer=row["correct_answer"],
                is_correct=bool(row["is_correct"]),
                explanation=row["explanation"],
                source_excerpt=row["source_excerpt"],
            )
            for row in rows
        ]
