from dataclasses import dataclass
from datetime import date

from src.repository.database import Database


@dataclass(frozen=True)
class StudyGoal:
    document_id: int
    exam_date: date
    daily_minutes: int


class GoalRepository:
    def __init__(self, db: Database):
        self.db = db

    def list_goals(self) -> list[StudyGoal]:
        with self.db.connect() as conn:
            rows = conn.execute(
                "SELECT document_id, exam_date, daily_minutes FROM study_goals ORDER BY exam_date, document_id"
            ).fetchall()
        return [StudyGoal(row["document_id"], date.fromisoformat(row["exam_date"]), row["daily_minutes"]) for row in rows]

    def save_goal(self, document_id: int, exam_date: date, daily_minutes: int):
        if exam_date < date.today() or not 5 <= daily_minutes <= 120:
            raise ValueError("Choisissez une date à venir et entre 5 et 120 minutes.")
        with self.db.connect() as conn:
            conn.execute(
                """INSERT INTO study_goals(document_id, exam_date, daily_minutes)
                   VALUES (?, ?, ?)
                   ON CONFLICT(document_id) DO UPDATE SET
                   exam_date = excluded.exam_date, daily_minutes = excluded.daily_minutes""",
                (document_id, exam_date.isoformat(), daily_minutes),
            )

    def delete_goal(self, document_id: int):
        with self.db.connect() as conn:
            conn.execute("DELETE FROM study_goals WHERE document_id = ?", (document_id,))
