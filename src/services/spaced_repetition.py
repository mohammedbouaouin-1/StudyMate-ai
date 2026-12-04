from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from src.models.schemas import TopicStatsSchema


@dataclass(frozen=True)
class ReviewScheduleItem:
    """Échéance de révision calculée pour une notion selon l'algorithme SM-2."""

    topic_id: int
    topic_name: str
    ease_factor: float
    interval_days: int
    next_review_date: datetime
    days_until_due: int
    due_label: str


class SpacedRepetitionService:
    """Planificateur de répétition espacée inspiré de l'algorithme SM-2."""

    def __init__(self, max_interval_days: int = 30) -> None:
        self.max_interval_days = max_interval_days

    def schedule_topic(
        self,
        stats: TopicStatsSchema,
        now: datetime | None = None,
    ) -> ReviewScheduleItem:
        current_time = now or datetime.now(UTC)

        if stats.attempts_count == 0 or stats.last_activity is None:
            return ReviewScheduleItem(
                topic_id=stats.topic_id,
                topic_name=stats.topic_name,
                ease_factor=2.5,
                interval_days=0,
                next_review_date=current_time,
                days_until_due=0,
                due_label="Jamais révisée",
            )

        quality = round(min(max(stats.success_rate, 0.0), 1.0) * 5.0)
        ease_factor = max(
            1.3,
            2.5 + (0.1 - (5 - quality) * (0.08 + (5 - quality) * 0.02)),
        )
        ease_factor = round(ease_factor, 2)

        if quality < 3 or stats.attempts_count <= 2:
            interval_days = 1
        elif stats.attempts_count <= 5:
            interval_days = 3
        else:
            steps = max(1, (stats.attempts_count - 3) // 3)
            raw_interval = 3.0 * (ease_factor**steps)
            interval_days = min(self.max_interval_days, max(3, round(raw_interval)))

        last = stats.last_activity
        if last.tzinfo is None:
            last = last.replace(tzinfo=UTC)

        next_review_date = last + timedelta(days=interval_days)
        delta_days = (next_review_date.date() - current_time.date()).days

        if delta_days < 0:
            due_label = f"En retard ({abs(delta_days)} j)"
        elif delta_days == 0:
            due_label = "À revoir aujourd'hui"
        elif delta_days == 1:
            due_label = "Dans 1 jour"
        else:
            due_label = f"Dans {delta_days} jours"

        return ReviewScheduleItem(
            topic_id=stats.topic_id,
            topic_name=stats.topic_name,
            ease_factor=ease_factor,
            interval_days=interval_days,
            next_review_date=next_review_date,
            days_until_due=delta_days,
            due_label=due_label,
        )

    def build_schedule(
        self,
        topic_stats: list[TopicStatsSchema],
        now: datetime | None = None,
    ) -> list[ReviewScheduleItem]:
        current_time = now or datetime.now(UTC)
        items = [self.schedule_topic(stats, now=current_time) for stats in topic_stats]

        def sort_key(item: ReviewScheduleItem) -> tuple[int, int, str]:
            # Place les notions jamais révisées juste après les notions en retard
            never_reviewed = 1 if item.due_label == "Jamais révisée" else 0
            if item.days_until_due < 0:
                urgency_bucket = 0
            elif never_reviewed:
                urgency_bucket = 1
            elif item.days_until_due == 0:
                urgency_bucket = 2
            else:
                urgency_bucket = 3
            return (urgency_bucket, item.days_until_due, item.topic_name)

        items.sort(key=sort_key)
        return items
