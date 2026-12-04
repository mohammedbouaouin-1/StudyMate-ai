"""Un accueil centré sur la prochaine action."""
from datetime import date, timedelta

import streamlit as st

from app.course_labels import document_labels
from app.navigation import go_to
from src.repository.document_repository import DocumentRepository
from src.repository.goal_repository import GoalRepository
from src.services.analytics_service import AnalyticsService
from src.services.daily_plan import build_daily_plan
from src.services.recommendation_service import RecommendationService


def render_dashboard_view(
    doc_repo: DocumentRepository,
    analytics: AnalyticsService,
    recommender: RecommendationService,
) -> None:
    labels = document_labels(doc_repo)
    if not labels:
        st.subheader("Commencez avec un cours")
        st.write("Importez un PDF, un fichier texte ou Markdown pour préparer vos révisions.")
        if st.button("Ajouter mon premier cours", type="primary"):
            go_to("Mes cours")
        return

    overview = analytics.get_overview()
    a, b, c = st.columns(3)
    a.metric("Cours", len(labels))
    b.metric("Score moyen", f"{overview.average_score:.0f} %" if overview.attempts_count else "—")
    c.metric("Notions à revoir", overview.to_review_count)

    goals = GoalRepository(doc_repo.db)
    all_goals = goals.list_goals()
    active = [goal for goal in all_goals if goal.exam_date >= date.today()]
    by_doc = {goal.document_id: goal for goal in all_goals}
    st.subheader("Mon programme du jour")
    if active:
        selected = st.selectbox("Objectif d'examen", [goal.document_id for goal in active],
                                format_func=lambda i: labels[i], key="daily_goal")
        goal = by_doc[selected]
        days = (goal.exam_date - date.today()).days
        st.caption(f"Examen dans {days} jour(s) · {goal.daily_minutes} min par jour pour ce cours.")
        recommendations = recommender.recommend_next_revisions(
            analytics.get_topic_stats(document_id=selected), top_k=3
        )
        tasks = build_daily_plan(goal.daily_minutes, recommendations)
        if not tasks:
            st.info("Ajoutez des notions dans ce cours pour préparer votre programme.")
        for task in tasks:
            with st.container(border=True):
                left, right = st.columns([3, 1], vertical_alignment="center")
                left.text(f"{task.topic} · {task.minutes} min")
                left.caption(task.reason)
                if right.button("Réviser", key=f"daily_{selected}_{task.topic}", use_container_width=True):
                    st.session_state["quiz_target"] = {
                        "doc_id": selected, "topic": task.topic, "difficulty": task.difficulty,
                    }
                    go_to("Générer un quiz")
        st.caption("Programme indicatif par cours, recalculé à partir des résultats. Les durées ne sont pas chronométrées.")
    else:
        st.write("Fixez une date d'examen et un temps de travail pour obtenir un programme personnalisé.")
        if st.button("Commencer un quiz", type="primary"):
            go_to("Générer un quiz")

    with st.expander("Mes objectifs d’examen", expanded=not active):
        doc_id = st.selectbox("Cours", list(labels), format_func=labels.get, key="goal_doc")
        existing = by_doc.get(doc_id)
        with st.form(f"goal_form_{doc_id}"):
            day = st.date_input("Date d'examen",
                                value=max(date.today(), existing.exam_date) if existing else date.today() + timedelta(days=7),
                                min_value=date.today())
            minutes = st.number_input("Minutes disponibles par jour", 5, 120,
                                      existing.daily_minutes if existing else 30, step=5)
            if st.form_submit_button("Enregistrer mon objectif", type="primary"):
                goals.save_goal(doc_id, day, minutes)
                st.rerun()
        if existing and st.button("Supprimer cet objectif"):
            goals.delete_goal(doc_id)
            st.rerun()

    st.divider()
    left, right = st.columns(2)
    if left.button("Poser une question", use_container_width=True):
        go_to("Tuteur IA")
    if right.button("Faire une courte séance", use_container_width=True):
        go_to("Rendez-vous")
