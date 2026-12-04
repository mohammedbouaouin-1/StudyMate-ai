import html
import random

import streamlit as st

from app.styles import render_html
from src.repository.document_repository import DocumentRepository
from src.repository.quiz_repository import QuizRepository, StoredQuestion


def render_flashcards_view(
    doc_repo: DocumentRepository,
    quiz_repo: QuizRepository,
) -> None:
    documents = doc_repo.list_documents()
    if not documents:
        st.info("Importez un cours et générez un quiz pour réviser en mode fiches.")
        return

    counts: dict[str, int] = {}
    for doc in documents:
        counts[doc.name] = counts.get(doc.name, 0) + 1
    doc_map = {
        doc.id: f"#{doc.id} — {doc.name}" if counts[doc.name] > 1 else doc.name
        for doc in documents
        if doc.id is not None
    }

    selected_doc_id = st.selectbox(
        "Cours à réviser",
        options=list(doc_map.keys()),
        format_func=lambda doc_id: doc_map[doc_id],
        key="flashcards_doc_select",
    )

    quizzes = quiz_repo.list_quizzes_for_document(selected_doc_id)
    all_questions: list[StoredQuestion] = []
    seen_statements: set[str] = set()
    for quiz in quizzes:
        for question in quiz_repo.get_quiz_questions(quiz.id):
            key = question.statement.strip().casefold()
            if key not in seen_statements:
                seen_statements.add(key)
                all_questions.append(question)

    if not all_questions:
        st.info(
            "Aucune fiche disponible pour ce cours. Générez d'abord un quiz dans « Générer un quiz »."
        )
        return

    order_key = f"flashcard_order_{selected_doc_id}"
    idx_key = f"flashcard_idx_{selected_doc_id}"
    reveal_key = f"flashcard_reveal_{selected_doc_id}"

    question_ids = [q.id for q in all_questions]
    if order_key not in st.session_state or set(st.session_state[order_key]) != set(question_ids):
        st.session_state[order_key] = question_ids
        st.session_state[idx_key] = 0
        st.session_state[reveal_key] = False

    ordered_ids: list[int] = st.session_state[order_key]
    by_id = {q.id: q for q in all_questions}
    current_idx = min(st.session_state.get(idx_key, 0), len(ordered_ids) - 1)
    card = by_id[ordered_ids[current_idx]]
    is_revealed = bool(st.session_state.get(reveal_key, False))

    st.progress(
        (current_idx + 1) / len(ordered_ids),
        text=f"Fiche {current_idx + 1} sur {len(ordered_ids)}",
    )

    answer_block = ""
    card_cls = "sm-bristol"
    if is_revealed:
        card_cls = "sm-bristol sm-bristol-revealed"
        excerpt_html = (
            f'<div class="sm-excerpt">Extrait du cours : « {html.escape(card.source_excerpt)} »</div>'
            if card.source_excerpt
            else ""
        )
        answer_block = (
            f'<div class="sm-bristol-answer">'
            f'<div class="sm-bristol-answer-title">Réponse : {html.escape(card.correct_answer)}</div>'
            f'<div style="color:#3D3832; font-size:0.96rem;">{html.escape(card.explanation)}</div>'
            f"{excerpt_html}"
            f"</div>"
        )

    render_html(
        f"""
        <div class="{card_cls}">
            <div class="sm-bristol-kicker">
                {html.escape(card.topic_name)} · Niveau {html.escape(card.difficulty)}
            </div>
            <div class="sm-bristol-question">{html.escape(card.statement)}</div>
            {answer_block}
        </div>
        """
    )

    c_prev, c_reveal, c_next, c_shuffle = st.columns([1, 2, 1, 1])
    with c_prev:
        if st.button("Précédente", use_container_width=True, disabled=(current_idx == 0)):
            st.session_state[idx_key] = max(0, current_idx - 1)
            st.session_state[reveal_key] = False
            st.rerun()
    with c_reveal:
        btn_label = "Masquer la réponse" if is_revealed else "Révéler la réponse"
        if st.button(btn_label, type="primary", use_container_width=True):
            st.session_state[reveal_key] = not is_revealed
            st.rerun()
    with c_next:
        if st.button(
            "Suivante",
            use_container_width=True,
            disabled=(current_idx >= len(ordered_ids) - 1),
        ):
            st.session_state[idx_key] = min(len(ordered_ids) - 1, current_idx + 1)
            st.session_state[reveal_key] = False
            st.rerun()
    with c_shuffle:
        if st.button("Mélanger", use_container_width=True):
            shuffled = list(ordered_ids)
            random.shuffle(shuffled)
            st.session_state[order_key] = shuffled
            st.session_state[idx_key] = 0
            st.session_state[reveal_key] = False
            st.rerun()
