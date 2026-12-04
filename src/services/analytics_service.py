from dataclasses import dataclass
from datetime import datetime

import pandas as pd

from src.models.schemas import DifficultyLevel, MasteryStatus, TopicStatsSchema
from src.repository.database import Database


@dataclass(frozen=True)
class PerformanceOverview:
    attempts_count: int
    total_answers: int
    average_score: float
    best_score: float
    to_review_count: int
    in_progress_count: int
    mastered_count: int


class AnalyticsService:
    def __init__(self, db: Database | None = None, min_observations: int = 3) -> None:
        self.db = db
        self.min_observations = min_observations

    def classify_mastery(self, attempts_count: int, success_rate: float) -> MasteryStatus:
        if attempts_count == 0:
            return "non_evaluee"
        if attempts_count < self.min_observations:
            return "en_progression" if success_rate >= 0.5 else "a_revoir"
        if success_rate < 0.6:
            return "a_revoir"
        if success_rate < 0.85:
            return "en_progression"
        return "plutot_maitrisee"

    def confidence_label(self, attempts_count: int) -> str:
        if attempts_count < self.min_observations:
            return "Faible"
        if attempts_count < 8:
            return "Moyenne"
        return "Élevée"

    def suggest_difficulty(self, attempts_count: int, success_rate: float) -> DifficultyLevel:
        if attempts_count < self.min_observations:
            return "facile" if success_rate < 0.5 and attempts_count > 0 else "moyen"
        if success_rate < 0.55:
            return "facile"
        if success_rate < 0.80:
            return "moyen"
        return "difficile"

    def get_topic_stats(self, document_id: int | None = None) -> list[TopicStatsSchema]:
        if self.db is None:
            raise ValueError("Une instance Database est requise pour lire les statistiques.")

        query = """
            SELECT topic_id, topic_name, attempts_count, correct_count, success_rate, last_activity
            FROM topic_stats
        """
        params: tuple[object, ...] = ()
        if document_id is not None:
            query += " WHERE document_id = ?"
            params = (document_id,)
        query += " ORDER BY success_rate ASC, attempts_count DESC, topic_name ASC"

        with self.db.connect() as conn:
            rows = conn.execute(query, params).fetchall()

        results: list[TopicStatsSchema] = []
        for row in rows:
            attempts_count = int(row["attempts_count"])
            success_rate = float(row["success_rate"])
            last_raw = row["last_activity"]
            last_activity = datetime.fromisoformat(last_raw) if last_raw else None

            results.append(
                TopicStatsSchema(
                    topic_id=int(row["topic_id"]),
                    topic_name=row["topic_name"],
                    attempts_count=attempts_count,
                    correct_count=int(row["correct_count"]),
                    success_rate=success_rate,
                    last_activity=last_activity,
                    status=self.classify_mastery(attempts_count, success_rate),
                )
            )
        return results

    def get_score_history_df(self, document_id: int | None = None) -> pd.DataFrame:
        if self.db is None:
            raise ValueError("Une instance Database est requise pour lire l'historique.")

        query = """
            SELECT
                a.id AS attempt_id,
                a.quiz_id,
                d.name AS document_name,
                a.started_at,
                a.score,
                a.duration_seconds
            FROM attempts a
            JOIN quizzes qz ON qz.id = a.quiz_id
            JOIN documents d ON d.id = qz.document_id
        """
        params: tuple[object, ...] = ()
        if document_id is not None:
            query += " WHERE qz.document_id = ?"
            params = (document_id,)
        query += " ORDER BY a.id ASC"

        with self.db.connect() as conn:
            rows = conn.execute(query, params).fetchall()

        if not rows:
            return pd.DataFrame(
                columns=[
                    "attempt_id",
                    "quiz_id",
                    "document_name",
                    "started_at",
                    "score",
                    "duration_seconds",
                ]
            )

        data = [dict(row) for row in rows]
        df = pd.DataFrame(data)
        df["started_at"] = pd.to_datetime(df["started_at"])
        return df

    def get_topic_stats_df(self, document_id: int | None = None) -> pd.DataFrame:
        stats = self.get_topic_stats(document_id=document_id)
        if not stats:
            return pd.DataFrame(
                columns=[
                    "topic_id",
                    "Notion",
                    "Réponses",
                    "Bonnes réponses",
                    "Taux de réussite (%)",
                    "Statut",
                    "Confiance",
                ]
            )

        status_labels = {
            "a_revoir": "À revoir",
            "en_progression": "En progression",
            "plutot_maitrisee": "Plutôt maîtrisée",
            "non_evaluee": "Non évaluée",
        }

        rows = [
            {
                "topic_id": item.topic_id,
                "Notion": item.topic_name,
                "Réponses": item.attempts_count,
                "Bonnes réponses": item.correct_count,
                "Taux de réussite (%)": round(item.success_rate * 100.0, 1),
                "Statut": status_labels[item.status],
                "Confiance": self.confidence_label(item.attempts_count),
            }
            for item in stats
        ]
        return pd.DataFrame(rows)

    def get_overview(self, document_id: int | None = None) -> PerformanceOverview:
        history_df = self.get_score_history_df(document_id=document_id)
        topic_stats = self.get_topic_stats(document_id=document_id)

        attempts_count = len(history_df)
        average_score = round(float(history_df["score"].mean()), 1) if attempts_count else 0.0
        best_score = round(float(history_df["score"].max()), 1) if attempts_count else 0.0
        # Les réponses sans notion associée font aussi partie de l'historique.
        query = """
            SELECT COUNT(a.id)
            FROM answers a
            JOIN attempts t ON t.id = a.attempt_id
            JOIN quizzes q ON q.id = t.quiz_id
        """
        params = ()
        if document_id is not None:
            query += " WHERE q.document_id = ?"
            params = (document_id,)
        with self.db.connect() as conn:
            total_answers = int(conn.execute(query, params).fetchone()[0])

        return PerformanceOverview(
            attempts_count=attempts_count,
            total_answers=total_answers,
            average_score=average_score,
            best_score=best_score,
            to_review_count=sum(1 for item in topic_stats if item.status == "a_revoir"),
            in_progress_count=sum(1 for item in topic_stats if item.status == "en_progression"),
            mastered_count=sum(1 for item in topic_stats if item.status == "plutot_maitrisee"),
        )
