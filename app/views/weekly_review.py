"""Bilan des quiz terminés pendant les sept derniers jours."""
from datetime import UTC, datetime, timedelta

import streamlit as st

from src.repository.attempt_repository import AttemptRepository


def render_weekly_review(repository: AttemptRepository):
    st.caption("Sept derniers jours · résultats de vos quiz enregistrés.")
    cutoff = datetime.now(UTC) - timedelta(days=7)
    recent = []
    for attempt in repository.list_attempts():
        if not attempt.completed_at:
            continue
        completed = datetime.fromisoformat(attempt.completed_at)
        if completed.tzinfo is None:
            completed = completed.replace(tzinfo=UTC)
        if completed >= cutoff:
            recent.append(attempt)
    if not recent:
        st.info("Aucun quiz terminé pendant cette période.")
        return
    total = sum(item.total_questions for item in recent)
    correct = sum(item.correct_answers for item in recent)
    a, b, c = st.columns(3)
    a.metric("Quiz terminés", len(recent))
    b.metric("Réponses", total)
    c.metric("Réussite", f"{correct / total:.0%}" if total else "—")
    st.caption("Les quiz de démonstration peuvent être inclus ; ces scores ne prouvent pas une maîtrise réelle.")
    courses = {}
    for attempt in recent:
        course = courses.setdefault(attempt.document_name, [0, 0])
        course[0] += attempt.correct_answers
        course[1] += attempt.total_questions
    rows = [{"Cours": name, "Bonnes réponses": scores[0], "Total": scores[1],
             "Réussite": f"{scores[0] / scores[1]:.0%}" if scores[1] else "—"}
            for name, scores in courses.items()]
    st.dataframe(rows, hide_index=True, use_container_width=True)
    st.caption("Reprenez les notions les moins réussies dans Réviser, puis fixez votre objectif sur l’accueil.")
