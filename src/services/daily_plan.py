"""Un programme indicatif fondé sur les priorités déjà calculées."""
from dataclasses import dataclass

from src.services.recommendation_service import RevisionRecommendation


@dataclass(frozen=True)
class StudyTask:
    topic: str
    minutes: int
    reason: str
    difficulty: str


def build_daily_plan(minutes: int, recommendations: list[RevisionRecommendation]) -> list[StudyTask]:
    if not 5 <= minutes <= 120:
        raise ValueError("Le temps disponible doit être compris entre 5 et 120 minutes.")
    if not recommendations:
        return []
    count = min(3, len(recommendations), minutes // 5)
    selected = sorted(recommendations, key=lambda rec: (-rec.priority_score, rec.topic_name))[:count]
    base, extra = divmod(minutes, count)
    return [
        StudyTask(rec.topic_name, base + int(index < extra), rec.reason, rec.suggested_difficulty)
        for index, rec in enumerate(selected)
    ]
