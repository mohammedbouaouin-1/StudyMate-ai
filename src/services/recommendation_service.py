from dataclasses import dataclass
from datetime import UTC, datetime

from src.models.schemas import DifficultyLevel, MasteryStatus, TopicStatsSchema
from src.services.analytics_service import AnalyticsService


@dataclass(frozen=True)
class RevisionRecommendation:
    topic_id: int
    topic_name: str
    section_id: int | None
    priority_score: float
    suggested_difficulty: DifficultyLevel
    status: MasteryStatus
    reason: str


class RecommendationService:
    def __init__(
        self,
        failure_weight: float = 0.60,
        recency_weight: float = 0.25,
        low_sample_bonus: float = 0.15,
        cold_start_priority: float = 0.75,
        recency_horizon_days: float = 7.0,
    ) -> None:
        self.failure_weight = failure_weight
        self.recency_weight = recency_weight
        self.low_sample_bonus = low_sample_bonus
        self.cold_start_priority = cold_start_priority
        self.recency_horizon_days = recency_horizon_days
        self._analytics = AnalyticsService()

    def compute_priority(
        self,
        stats: TopicStatsSchema,
        now: datetime | None = None,
    ) -> tuple[float, str]:
        if stats.attempts_count == 0:
            return (
                self.cold_start_priority,
                "Notion pas encore évaluée (priorité d'exploration).",
            )

        current_time = now or datetime.now(UTC)
        failure_rate = 1.0 - stats.success_rate

        days_since_last = 0.0
        if stats.last_activity is not None:
            last = stats.last_activity
            if last.tzinfo is None:
                last = last.replace(tzinfo=UTC)
            days_since_last = max(0.0, (current_time - last).total_seconds() / 86400.0)

        recency_factor = min(days_since_last / self.recency_horizon_days, 1.0)
        sample_bonus = self.low_sample_bonus if stats.attempts_count < 3 else 0.0

        priority = round(
            self.failure_weight * failure_rate
            + self.recency_weight * recency_factor
            + sample_bonus,
            4,
        )
        reason = (
            f"Taux de réussite de {stats.success_rate * 100:.0f}% "
            f"sur {stats.attempts_count} réponse(s), "
            f"dernière activité il y a {days_since_last:.1f} jour(s)."
        )
        return priority, reason

    def recommend_next_revisions(
        self,
        topic_stats: list[TopicStatsSchema],
        section_id_by_topic: dict[int, int | None] | None = None,
        top_k: int = 3,
        now: datetime | None = None,
    ) -> list[RevisionRecommendation]:
        section_map = section_id_by_topic or {}
        ranked: list[RevisionRecommendation] = []

        for stats in topic_stats:
            priority, reason = self.compute_priority(stats, now=now)
            difficulty = self._analytics.suggest_difficulty(
                stats.attempts_count, stats.success_rate
            )
            ranked.append(
                RevisionRecommendation(
                    topic_id=stats.topic_id,
                    topic_name=stats.topic_name,
                    section_id=section_map.get(stats.topic_id),
                    priority_score=priority,
                    suggested_difficulty=difficulty,
                    status=stats.status,
                    reason=reason,
                )
            )

        ranked.sort(key=lambda item: (-item.priority_score, item.topic_name))
        return ranked[:top_k]
