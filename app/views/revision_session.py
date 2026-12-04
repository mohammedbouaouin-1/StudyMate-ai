"""Un rendez-vous court, sans génération IA ni score artificiel."""
import html
from datetime import date
import sqlite3

import streamlit as st

from app.styles import render_html
from src.repository.document_repository import DocumentRepository
from src.repository.flashcard_repository import FlashcardRepository
from src.repository.notebook_repository import NotebookRepository
from src.repository.quiz_repository import QuizRepository
from src.services.analytics_service import AnalyticsService
from src.services.revision_session import build_revision_session


def render_revision_session(
    doc_repo: DocumentRepository,
    quiz_repo: QuizRepository,
    analytics: AnalyticsService,
) -> None:
    documents = {doc.id: doc.name for doc in doc_repo.list_documents() if doc.id is not None}
    if not documents:
        st.info("Le rendez-vous commence avec un cours. Ajoutez-en un dans votre bibliothèque.")
        return

    repository = FlashcardRepository(quiz_repo.db)
    state_key = "short_revision_session"
    session = st.session_state.get(state_key)

    if session is None:
        st.subheader("Combien de temps avez-vous devant vous ?")
        minutes = st.radio("Durée estimée", [5, 10, 20], horizontal=True,
                           format_func=lambda value: f"{value} min")
        doc_id = st.selectbox(
            "Dans quel cours ?", [None, *documents],
            format_func=lambda value: documents.get(value, "Tous mes cours"),
        )
        st.caption("Environ une minute par fiche, sans chronomètre imposé. Une séance peut être plus courte si peu de fiches sont disponibles.")
        if st.button("Préparer mon rendez-vous", type="primary"):
            mistakes = NotebookRepository(quiz_repo.db).list_mistakes(doc_id)
            selected = [doc_id] if doc_id is not None else list(documents)
            cards = []
            for identifier in selected:
                for card in quiz_repo.get_flashcards_for_document(identifier):
                    cards.append((documents[identifier], card))
            # Les erreurs peuvent porter sur une autre version d'une fiche.
            known = {card.id for _, card in cards}
            missing_by_quiz = {}
            mistakes_by_id = {mistake.question_id: mistake for mistake in mistakes}
            for mistake in mistakes:
                if not mistake.resolved and mistake.question_id not in known:
                    missing_by_quiz.setdefault(mistake.quiz_id, set()).add(mistake.question_id)
            for quiz_id, question_ids in missing_by_quiz.items():
                for card in quiz_repo.get_quiz_questions(quiz_id):
                    if card.id in question_ids:
                        course = mistakes_by_id[card.id].document_name
                        cards.append((course, card))
            steps = build_revision_session(
                minutes, cards, mistakes, repository.get_reviews(),
                analytics.get_topic_stats(document_id=doc_id), date.today(),
            )
            if not steps:
                st.info("Pas de fiche prioritaire ici. Vous pouvez créer un quiz ou revenir aux fiches plus tard.")
                return
            st.session_state[state_key] = {"steps": steps, "position": 0, "revealed": False, "ratings": []}
            st.rerun()
        return

    steps = session["steps"]
    position = session["position"]
    if position >= len(steps):
        st.subheader("La page du jour est tournée.")
        ratings = session["ratings"]
        st.write(f"{len(ratings)} fiche(s) travaillée(s). Leurs prochaines échéances sont enregistrées.")
        st.caption(f"{ratings.count(1)} à reprendre · {ratings.count(3)} difficiles · {ratings.count(5)} bien retenues")
        st.caption("Il s'agit d'une auto-évaluation, pas d'une nouvelle note de quiz. Les ratures sont résolues en retentant le quiz original.")
        if st.button("Un autre rendez-vous"):
            del st.session_state[state_key]
            st.rerun()
        return

    step = steps[position]
    card = step.question
    st.progress(position / len(steps), text=f"{position} fiche(s) travaillée(s) sur {len(steps)}")
    with st.container(border=True):
        st.caption(f"Fiche {position + 1} · {step.course_name} · {card.topic_name}")
        st.caption(step.reason)
        render_html(f'<div class="sm-question">{html.escape(card.statement)}</div>')
        if session["revealed"]:
            st.divider()
            st.caption("Ce qu'il fallait retrouver")
            render_html(f'<div class="sm-question">{html.escape(card.correct_answer)}</div>')
            st.write(card.explanation)
            if card.source_excerpt:
                with st.expander("Retour au passage du cours"):
                    st.text(card.source_excerpt)
        elif st.button("Retourner la fiche", type="primary"):
            session["revealed"] = True
            st.rerun()

    if session["revealed"]:
        st.write("Comment était votre souvenir avant de lire la réponse ?")
        for column, (label, quality) in zip(st.columns(3), [
            ("À revoir", 1), ("Difficile", 3), ("Bien retenue", 5),
        ], strict=True):
            if column.button(label, key=f"session_{card.id}_{quality}", use_container_width=True):
                try:
                    repository.save_rating(card.id, quality, date.today())
                except sqlite3.IntegrityError:
                    st.warning("Cette fiche n'existe plus. Recommencez une séance.")
                    return
                session["ratings"].append(quality)
                session.update(position=position + 1, revealed=False)
                st.rerun()

    if st.button("Terminer ici"):
        session["position"] = len(steps)
        st.rerun()
