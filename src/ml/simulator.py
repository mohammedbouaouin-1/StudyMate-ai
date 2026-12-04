import random
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import pandas as pd

from src.models.schemas import TopicStatsSchema
from src.services.analytics_service import AnalyticsService
from src.services.recommendation_service import RecommendationService


@dataclass
class SimulatedTopic:
    topic_id: int
    name: str
    mastery: float
    attempts: int = 0
    correct: int = 0
    last_seen_day: int | None = None


def compare_revision_strategies(
    n_students: int = 30,
    n_topics: int = 6,
    n_sessions: int = 18,
    seed: int = 42,
) -> pd.DataFrame:
    rows: list[dict[str, object]] = []
    for student_idx in range(n_students):
        student_seed = seed + student_idx
        linear_final, linear_min = _run_student(
            strategy="lineaire",
            n_topics=n_topics,
            n_sessions=n_sessions,
            seed=student_seed,
        )
        adaptive_final, adaptive_min = _run_student(
            strategy="adaptative",
            n_topics=n_topics,
            n_sessions=n_sessions,
            seed=student_seed,
        )
        rows.append(
            {
                "student_id": student_idx + 1,
                "maitrise_moyenne_lineaire": round(linear_final, 4),
                "maitrise_moyenne_adaptative": round(adaptive_final, 4),
                "maitrise_min_lineaire": round(linear_min, 4),
                "maitrise_min_adaptative": round(adaptive_min, 4),
            }
        )
    return pd.DataFrame(rows)


def generate_training_dataset(
    n_students: int = 40,
    n_topics: int = 6,
    n_sessions: int = 20,
    seed: int = 42,
) -> pd.DataFrame:
    rng = random.Random(seed)
    records: list[dict[str, float | int]] = []

    for student_idx in range(n_students):
        topics = [
            SimulatedTopic(
                topic_id=i + 1,
                name=f"Notion {i + 1}",
                mastery=rng.uniform(0.15, 0.75),
            )
            for i in range(n_topics)
        ]

        for day in range(1, n_sessions + 1):
            topic = rng.choice(topics)
            days_since = (day - topic.last_seen_day) if topic.last_seen_day is not None else 7
            effective_mastery = max(0.05, topic.mastery - 0.015 * min(days_since, 10))
            difficulty_code = rng.choice([0, 1, 2])
            difficulty_penalty = {0: -0.10, 1: 0.0, 2: 0.12}[difficulty_code]

            prob_success = min(max(effective_mastery - difficulty_penalty, 0.05), 0.95)
            prev_rate = (topic.correct / topic.attempts) if topic.attempts > 0 else 0.5

            succeeded = int(rng.random() < prob_success)
            records.append(
                {
                    "student_id": student_idx + 1,
                    "attempts_count": topic.attempts,
                    "prev_success_rate": round(prev_rate, 4),
                    "days_since_last": days_since,
                    "difficulty_code": difficulty_code,
                    "will_succeed": succeeded,
                }
            )

            topic.attempts += 1
            topic.correct += succeeded
            topic.last_seen_day = day
            topic.mastery = min(0.98, topic.mastery + (0.08 if succeeded else 0.12))

    return pd.DataFrame(records)


def _run_student(
    strategy: str,
    n_topics: int,
    n_sessions: int,
    seed: int,
    questions_per_session: int = 5,
) -> tuple[float, float]:
    rng = random.Random(seed)
    analytics = AnalyticsService()
    recommender = RecommendationService()
    base_date = datetime(2026, 1, 1, tzinfo=UTC)

    topics = [
        SimulatedTopic(
            topic_id=i + 1,
            name=f"Notion {i + 1}",
            mastery=rng.uniform(0.15, 0.85),
        )
        for i in range(n_topics)
    ]

    for day in range(1, n_sessions + 1):
        current_date = base_date + timedelta(days=day)

        if strategy == "lineaire":
            chosen = topics[(day - 1) % n_topics]
        else:
            stats_list = [
                TopicStatsSchema(
                    topic_id=t.topic_id,
                    topic_name=t.name,
                    attempts_count=t.attempts,
                    correct_count=t.correct,
                    success_rate=(t.correct / t.attempts) if t.attempts > 0 else 0.0,
                    last_activity=(
                        base_date + timedelta(days=t.last_seen_day)
                        if t.last_seen_day is not None
                        else None
                    ),
                    status=analytics.classify_mastery(
                        t.attempts, (t.correct / t.attempts) if t.attempts > 0 else 0.0
                    ),
                )
                for t in topics
            ]
            top_rec = recommender.recommend_next_revisions(
                stats_list, top_k=1, now=current_date
            )[0]
            chosen = next(t for t in topics if t.topic_id == top_rec.topic_id)

        days_since = (day - chosen.last_seen_day) if chosen.last_seen_day is not None else 7
        effective_mastery = max(0.05, chosen.mastery - 0.015 * min(days_since, 10))

        session_correct = sum(
            int(rng.random() < effective_mastery) for _ in range(questions_per_session)
        )
        chosen.attempts += questions_per_session
        chosen.correct += session_correct
        chosen.last_seen_day = day

        # Plus la maîtrise initiale est faible, plus une séance ciblée fait progresser
        gain = 0.14 * (1.0 - chosen.mastery) + 0.03
        chosen.mastery = min(0.98, chosen.mastery + gain)

    masteries = [t.mastery for t in topics]
    return sum(masteries) / len(masteries), min(masteries)
