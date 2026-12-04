"""Accueil : indicateurs, raccourcis et prochaines révisions."""
import streamlit as st

from src.repository.attempt_repository import AttemptRepository
from src.repository.document_repository import DocumentRepository
from src.services.analytics_service import AnalyticsService
from src.services.recommendation_service import RecommendationService


def go_to(page: str) -> None:
    st.session_state["current_page"] = page
    st.rerun()


def render_dashboard_view(
    doc_repo: DocumentRepository,
    attempt_repo: AttemptRepository,
    analytics_service: AnalyticsService,
    recommender: RecommendationService,
) -> None:
    totals = doc_repo.count_totals()
    overview = analytics_service.get_overview()
    topics = analytics_service.get_topic_stats()

    with st.container(border=True):
        st.subheader("Un objectif à la fois.")
        st.write("Transformez vos cours en connaissances durables.")
        if st.button("Commencer à réviser", type="primary"):
            go_to("Générer un quiz" if totals["documents"] else "Mes cours")

    cards = st.columns(4)
    cards[0].metric("Cours", totals["documents"])
    cards[1].metric("Score moyen", f"{overview.average_score:.1f} %" if overview.attempts_count else "—")
    cards[2].metric("Sessions", overview.attempts_count)
    cards[3].metric("À revoir", overview.to_review_count)

    if not totals["documents"]:
        st.info("Importez un PDF, TXT ou Markdown pour démarrer.")
        return

    st.subheader("Accès rapide")
    actions = [
        ("Créer un quiz", "Testez vos connaissances.", "Générer un quiz"),
        ("Tuteur IA", "Clarifiez un point du cours.", "Tuteur IA"),
        ("Flashcards", "Mémorisez à votre rythme.", "Fiches de révision"),
        ("Planning", "Organisez vos révisions.", "Planning"),
    ]
    for column, (label, description, page) in zip(st.columns(len(actions)), actions, strict=True):
        with column, st.container(border=True):
            st.write(label)
            st.caption(description)
            if st.button("Ouvrir", key=f"dashboard_{page}", use_container_width=True):
                go_to(page)

    left, right = st.columns([3, 2], gap="large")
    with left:
        st.subheader("Vos priorités")
        recommendations = recommender.recommend_next_revisions(topic_stats=topics, top_k=3)
        if not recommendations:
            st.info("Les recommandations apparaîtront après l'ajout de notions.")
        for recommendation in recommendations:
            with st.container(border=True):
                st.text(recommendation.topic_name)
                st.text(recommendation.reason)
                st.caption(f"Niveau : {recommendation.suggested_difficulty}")
                if st.button("Réviser cette notion", key=f"revise_{recommendation.topic_id}"):
                    for doc in doc_repo.list_documents():
                        if any(t.id == recommendation.topic_id for t in doc_repo.get_topics(doc.id)):
                            st.session_state["quiz_target"] = {
                                "doc_id": doc.id,
                                "topic": recommendation.topic_name,
                                "difficulty": recommendation.suggested_difficulty,
                            }
                            break
                    go_to("Générer un quiz")

    with right:
        st.subheader("Votre progression")
        evaluated = [topic for topic in topics if topic.attempts_count > 0]
        with st.container(border=True):
            if evaluated:
                mastery = sum(topic.success_rate for topic in evaluated) / len(evaluated)
                mastery = min(1.0, max(0.0, mastery))
                st.metric("Réussite moyenne par notion", f"{mastery:.0%}")
                st.progress(mastery)
            else:
                st.caption("Aucune notion évaluée pour le moment.")
            st.caption(f"{len(evaluated)} notion(s) évaluée(s) sur {len(topics)}")
            if st.button("Voir mes statistiques"):
                go_to("Suivi & ML")

        st.subheader("Dernières sessions")
        recent = attempt_repo.list_attempts()[:4]
        if not recent:
            st.caption("Votre historique apparaîtra après votre premier quiz.")
        for attempt in recent:
            with st.container(border=True):
                st.text(attempt.document_name)
                st.caption(f"{attempt.correct_answers}/{attempt.total_questions} bonnes réponses")
                st.progress(min(1.0, max(0.0, attempt.score / 100)), text=f"{attempt.score:.0f} %")
