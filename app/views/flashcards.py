"""Révision active : afficher, mémoriser puis planifier la prochaine fiche."""
import random
from datetime import date

import streamlit as st

from src.repository.document_repository import DocumentRepository
from src.repository.flashcard_repository import FlashcardRepository
from src.repository.quiz_repository import QuizRepository


def render_flashcards_view(
    doc_repo: DocumentRepository,
    quiz_repo: QuizRepository,
) -> None:
    documents = {doc.id: doc.name for doc in doc_repo.list_documents() if doc.id is not None}
    if not documents:
        st.info("Importez un cours et générez un quiz pour obtenir vos premières fiches.")
        return

    target = st.session_state.pop("flashcard_target_doc", None)
    doc_ids = list(documents)
    if target in documents:
        st.session_state["flashcard_doc"] = target
    doc_id = st.selectbox(
        "Cours à réviser", doc_ids, key="flashcard_doc",
        format_func=lambda identifier: f"#{identifier} — {documents[identifier]}",
    )
    cards = {}
    seen = set()
    for quiz in quiz_repo.list_quizzes_for_document(doc_id):
        for question in quiz_repo.get_quiz_questions(quiz.id):
            signature = (question.topic_name, question.statement.strip().casefold())
            if signature not in seen:
                cards[question.id] = question
                seen.add(signature)

    if not cards:
        st.info("Aucune fiche pour ce cours. Générez d'abord un quiz.")
        return

    repository = FlashcardRepository(quiz_repo.db)
    reviews = repository.get_reviews()
    today = date.today()
    due = [qid for qid in cards if qid not in reviews or reviews[qid].due_date <= today]
    columns = st.columns(3)
    columns[0].metric("Fiches", len(cards))
    columns[1].metric("À réviser", len(due))
    columns[2].metric("Planifiées", len(cards) - len(due))

    mode = st.radio("Mode de révision", ["À réviser aujourd'hui", "Toutes les fiches"], horizontal=True)
    eligible = due if mode == "À réviser aujourd'hui" else list(cards)
    if not eligible:
        st.success("Toutes les fiches sont à jour ! Revenez à leur prochaine échéance.")
        return

    state_key = f"flashcards_{doc_id}_{mode}"
    state = st.session_state.setdefault(state_key, {"order": [], "position": 0, "revealed": False})
    if set(state["order"]) != set(eligible):
        state["order"] = eligible.copy()
        state["position"] = 0
        state["revealed"] = False

    order = state["order"]
    position = min(state["position"], len(order) - 1)
    card = cards[order[position]]
    review = reviews.get(card.id)
    st.progress((position + 1) / len(order), text=f"Fiche {position + 1} sur {len(order)}")
    with st.container(border=True):
        st.caption(f"{card.topic_name} · {card.difficulty}")
        st.text(card.statement)
        if review:
            st.caption(f"Prochaine échéance : {review.due_date:%d/%m/%Y}")
        if state["revealed"]:
            st.divider()
            st.caption("Réponse")
            st.text(card.correct_answer)
            st.write(card.explanation)
            if card.source_excerpt:
                with st.expander("Extrait du cours"):
                    st.text(card.source_excerpt)

    previous, reveal, following, shuffle = st.columns(4)
    if previous.button("Précédente", disabled=position == 0, use_container_width=True):
        state.update(position=position - 1, revealed=False)
        st.rerun()
    if reveal.button("Masquer" if state["revealed"] else "Révéler", type="primary", use_container_width=True):
        state["revealed"] = not state["revealed"]
        st.rerun()
    if following.button("Suivante", disabled=position == len(order) - 1, use_container_width=True):
        state.update(position=position + 1, revealed=False)
        st.rerun()
    if shuffle.button("Mélanger", use_container_width=True):
        random.shuffle(order)
        state.update(position=0, revealed=False)
        st.rerun()

    if state["revealed"]:
        st.subheader("Avez-vous retrouvé la réponse ?")
        st.caption("Votre auto-évaluation détermine la prochaine date de révision.")
        options = [("À revoir", 1), ("Difficile", 3), ("Bien retenue", 5)]
        for column, (label, quality) in zip(st.columns(3), options, strict=True):
            if column.button(label, key=f"rate_{card.id}_{quality}", use_container_width=True):
                result = repository.save_rating(card.id, quality, today)
                state.update(position=min(position + 1, len(order) - 1), revealed=False)
                st.session_state["flashcard_notice"] = f"Prochaine révision : {result.due_date:%d/%m/%Y}"
                st.rerun()

    if notice := st.session_state.pop("flashcard_notice", None):
        st.toast(notice)
