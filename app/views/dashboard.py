"""Accueil : indicateurs, raccourcis et prochaines révisions."""
import html

import streamlit as st

from app.styles import render_html

from src.repository.attempt_repository import AttemptRepository
from src.repository.document_repository import DocumentRepository
from src.repository.notebook_repository import NotebookRepository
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

    recommendations = recommender.recommend_next_revisions(topic_stats=topics, top_k=3)
    recent = attempt_repo.list_attempts()[:4]

    if not totals["documents"]:
        headline = "La première page est à vous."
        note = "Déposez un cours ici. Nous en ferons un carnet de questions, pas une pile de PDF."
        action, page = "Ajouter mon premier cours", "Mes cours"
    elif not overview.attempts_count:
        headline = "Et si vous fermiez le cours un instant ?"
        note = "Un premier quiz vous donnera un point de départ, sans enjeu de note."
        action, page = "Essayer un premier quiz", "Générer un quiz"
    elif recommendations:
        headline = f"Un détour par {recommendations[0].topic_name}"
        note = recommendations[0].reason
        action, page = "Retrouver mes priorités", "Planning"
    else:
        headline = "Reprendre là où vous en étiez."
        note = "Vos dernières réponses restent dans le carnet."
        action, page = "Revoir mes fiches", "Fiches de révision"

    render_html(
        f'<div class="sm-notebook"><div class="sm-kicker">Sur le coin du bureau</div>'
        f'<div class="sm-serif">{html.escape(headline)}</div>'
        f'<p>{html.escape(note)}</p></div>'
    )
    if st.button(action, type="primary"):
        go_to(page)

    cards = st.columns(4)
    cards[0].metric("Cours", totals["documents"])
    cards[1].metric("Score moyen", f"{overview.average_score:.1f} %" if overview.attempts_count else "—")
    cards[2].metric("Sessions", overview.attempts_count)
    cards[3].metric("À revoir", overview.to_review_count)

    if not totals["documents"]:
        st.info("Importez un PDF, TXT ou Markdown pour démarrer.")
        return

    pending_errors = sum(not item.resolved for item in NotebookRepository(doc_repo.db).list_mistakes())
    if pending_errors:
        with st.container(border=True):
            st.write(f"Il reste {pending_errors} question(s) à reprendre dans vos ratures.")
            if st.button("Ouvrir mon carnet d’erreurs"):
                go_to("Carnet d’erreurs")

    with st.container(border=True):
        st.write("Un moment entre deux cours ?")
        st.caption("Cinq minutes peuvent suffire pour reprendre quelques fiches oubliées.")
        if st.button("Préparer un rendez-vous"):
            go_to("Rendez-vous")

    st.subheader("À portée de main")
    actions = [
        ("Sans les notes", "Essayez de restituer un chapitre.", "Générer un quiz"),
        ("Un doute ?", "Retournez au passage qui vous pose problème.", "Tuteur IA"),
        ("Cartes de poche", "Retournez une fiche, puis jugez votre souvenir.", "Fiches de révision"),
        ("À noter", "Retrouvez vos prochains rendez-vous.", "Planning"),
    ]
    for column, (label, description, page) in zip(st.columns(len(actions)), actions, strict=True):
        with column, st.container(border=True):
            st.write(label)
            st.caption(description)
            if st.button("Y aller", key=f"dashboard_{page}", use_container_width=True):
                go_to(page)

    left, right = st.columns([3, 2], gap="large")
    with left:
        st.subheader("À reprendre dans les marges")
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
        st.subheader("Ce qui reste en mémoire")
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
            if st.button("Explorer le fil des connaissances"):
                go_to("Fil des connaissances")

        st.subheader("Les pages déjà tournées")
        if not recent:
            st.caption("Votre premier quiz laissera une trace ici.")
        for attempt in recent:
            with st.container(border=True):
                st.text(attempt.document_name)
                st.caption(f"{attempt.correct_answers}/{attempt.total_questions} bonnes réponses")
                st.progress(min(1.0, max(0.0, attempt.score / 100)), text=f"{attempt.score:.0f} %")
