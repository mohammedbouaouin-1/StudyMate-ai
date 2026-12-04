"""Répétition espacée d'une fiche : une fonction pure, facile à tester."""
from dataclasses import dataclass
from datetime import date, timedelta


@dataclass(frozen=True)
class CardReview:
    repetitions: int = 0
    interval_days: int = 0
    ease_factor: float = 2.5
    due_date: date | None = None


def review_card(previous: CardReview, quality: int, today: date) -> CardReview:
    """Applique SM-2 avec une note de mémorisation de 0 à 5."""
    if quality not in range(6):
        raise ValueError("La note doit être comprise entre 0 et 5.")

    ease = max(1.3, previous.ease_factor + 0.1 - (5 - quality) * (0.08 + (5 - quality) * 0.02))
    if quality < 3:
        repetitions, interval = 0, 1
    else:
        repetitions = previous.repetitions + 1
        if repetitions == 1:
            interval = 1
        elif repetitions == 2:
            interval = 6
        else:
            interval = max(1, round(previous.interval_days * previous.ease_factor))

    return CardReview(
        repetitions=repetitions,
        interval_days=interval,
        ease_factor=round(ease, 2),
        due_date=today + timedelta(days=interval),
    )
