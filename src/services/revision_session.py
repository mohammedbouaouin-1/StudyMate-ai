"""Compose une séance courte à partir du travail déjà présent dans le carnet."""
from dataclasses import dataclass
from datetime import date

from src.models.schemas import TopicStatsSchema
from src.repository.notebook_repository import Mistake
from src.repository.quiz_repository import StoredQuestion
from src.services.flashcard_review import CardReview


@dataclass(frozen=True)
class RevisionStep:
    question: StoredQuestion
    course_name: str
    reason: str
    minutes: int = 1


def build_revision_session(
    minutes: int,
    cards: list[tuple[str, StoredQuestion]],
    mistakes: list[Mistake],
    reviews: dict[int, CardReview],
    topics: list[TopicStatsSchema],
    today: date,
) -> list[RevisionStep]:
    """Priorité aux erreurs, puis aux fiches dues, puis aux notions fragiles."""
    if minutes not in (5, 10, 20):
        raise ValueError("Choisissez 5, 10 ou 20 minutes.")

    unresolved = {item.question_id: item for item in mistakes if not item.resolved}
    stats = {topic.topic_id: topic for topic in topics}
    candidates = []
    seen = set()

    for course_name, question in cards:
        if question.id in seen:
            continue
        seen.add(question.id)
        review = reviews.get(question.id)
        topic = stats.get(question.topic_id)
        if question.id in unresolved:
            count = unresolved[question.id].error_count
            priority = (0, -count, question.id)
            reason = f"Une rature à reprendre ({count} erreur(s) en quiz)."
        elif review and review.due_date and review.due_date <= today:
            priority = (1, review.due_date.toordinal(), question.id)
            reason = "Cette fiche est arrivée à échéance."
        elif topic and topic.attempts_count and topic.success_rate < 0.6:
            priority = (2, topic.success_rate, question.id)
            reason = f"Une notion encore fragile : {topic.success_rate:.0%} de réussite."
        elif review is None:
            priority = (3, 0, question.id)
            reason = "Une fiche que vous n'avez pas encore évaluée."
        else:
            # Une fiche déjà planifiée ne doit pas être revue inutilement.
            continue
        candidates.append((priority, RevisionStep(question, course_name, reason)))

    candidates.sort(key=lambda item: item[0])
    return [step for _, step in candidates[:minutes]]
