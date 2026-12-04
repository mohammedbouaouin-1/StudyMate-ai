"""Accueil : indicateurs, raccourcis et prochaines révisions."""
import html

import streamlit as st

from app.navigation import go_to
from app.styles import render_html, render_stat_strip

from src.repository.attempt_repository import AttemptRepository
from src.repository.document_repository import DocumentRepository
from src.repository.notebook_repository import NotebookRepository
from src.services.analytics_service import AnalyticsService
from src.services.recommendation_service import RecommendationService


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

    with st.container(border=False):
        left, right = st.columns([2, 1])
        with left:
            render_html(
                f'<div class="sm-notebook"><div class="sm-kicker">Aujourd’hui, sur le bureau</div>'
                f'<div class="sm-serif">{html.escape(headline)}</div>'
                f'<p>{html.escape(note)}</p></div>'
            )
            if st.button(action, type="primary", use_container_width=True):
                go_to(page)
        with right:
            with st.container(border=True):
                st.caption("UN MOMENT POUR SOI")
                st.subheader("Une petite séance")
                st.write("5, 10 ou 20 minutes. Une chose à la fois.")
                if st.button("Préparer un rendez-vous", use_container_width=True):
                    go_to("Rendez-vous")

    render_stat_strip([
        ("Cours", str(totals["documents"]), "Dans la bibliothèque"),
        ("Score moyen", f"{overview.average_score:.0f} %" if overview.attempts_count else "—", "Sur vos quiz"),
        ("Sessions", str(overview.attempts_count), "Pages déjà tournées"),
        ("À revoir", str(overview.to_review_count), "Notions à reprendre"),
    ])

    if not totals["documents"]:
        st.caption("Un PDF, un TXT ou un Markdown suffit pour commencer.")

    st.subheader("À portée de main")
    actions = [
        ("01", "Sans les notes", "Retrouvez ce que vous savez déjà.", "Générer un quiz", "Créer un quiz"),
        ("02", "Un doute ?", "Revenez au passage qui vous échappe.", "Tuteur IA", "Poser une question"),
        ("03", "Cartes de poche", "Testez votre souvenir, une fiche à la fois.", "Fiches de révision", "Ouvrir les fiches"),
        ("04", "À noter", "Repérez les prochaines révisions.", "Planning", "Voir mon planning"),
    ]
    for start in range(0, len(actions), 2):
        for column, (number, label, description, page, button) in zip(st.columns(2), actions[start:start + 2], strict=True):
            with column, st.container(border=True):
                render_html(
                    f'<div class="sm-quick"><span class="sm-quick-index">{number}</span>'
                    f'<div><div class="sm-quick-title">{label}</div>'
                    f'<div class="sm-quick-description">{description}</div></div></div>'
                )
                if st.button(button, key=f"dashboard_{page}", use_container_width=True):
                    go_to(page)

    if not totals["documents"]:
        return

    pending_errors = sum(not item.resolved for item in NotebookRepository(doc_repo.db).list_mistakes())
    if pending_errors:
        with st.container(border=True):
            st.write(f"Il reste {pending_errors} question(s) à reprendre dans vos ratures.")
            if st.button("Ouvrir mon carnet d’erreurs"):
                go_to("Carnet d’erreurs")

    left, right = st.columns(2, gap="medium")
    with left:
        st.subheader("À reprendre dans les marges")
        if not recommendations:
            st.info("Les recommandations apparaîtront après l'ajout de notions.")
        for recommendation in recommendations:
            with st.container(border=True):
                st.markdown(f"**{html.escape(recommendation.topic_name)}**")
                st.caption(recommendation.reason)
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
