"""Stockage des révisions de flashcards dans SQLite."""
from datetime import date

from src.repository.database import Database
from src.services.flashcard_review import CardReview, review_card


class FlashcardRepository:
    def __init__(self, db: Database) -> None:
        self.db = db

    def get_reviews(self) -> dict[int, CardReview]:
        with self.db.connect() as conn:
            rows = conn.execute(
                "SELECT question_id, repetitions, interval_days, ease_factor, due_date FROM flashcard_reviews"
            ).fetchall()
        return {row["question_id"]: self._from_row(row) for row in rows}

    def save_rating(self, question_id: int, quality: int, today: date) -> CardReview:
        with self.db.connect() as conn:
            row = conn.execute(
                "SELECT * FROM flashcard_reviews WHERE question_id = ?", (question_id,)
            ).fetchone()
            previous = self._from_row(row) if row else CardReview()
            review = review_card(previous, quality, today)
            conn.execute(
                """
                INSERT INTO flashcard_reviews
                    (question_id, repetitions, interval_days, ease_factor, due_date)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(question_id) DO UPDATE SET
                    repetitions=excluded.repetitions,
                    interval_days=excluded.interval_days,
                    ease_factor=excluded.ease_factor,
                    due_date=excluded.due_date
                """,
                (
                    question_id, review.repetitions, review.interval_days,
                    review.ease_factor, review.due_date.isoformat(),
                ),
            )
        return review

    @staticmethod
    def _from_row(row) -> CardReview:
        return CardReview(
            repetitions=row["repetitions"],
            interval_days=row["interval_days"],
            ease_factor=row["ease_factor"],
            due_date=date.fromisoformat(row["due_date"]),
        )
