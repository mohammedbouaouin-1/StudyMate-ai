"""Le carnet d'erreurs : comprendre, puis retenter le quiz original."""
import html

import streamlit as st

from app.navigation import go_to
from app.styles import render_html
from src.repository.notebook_repository import NotebookRepository


def render_mistakes_view(repository: NotebookRepository) -> None:
    mistakes = repository.list_mistakes()
    if not mistakes:
        render_html('<div class="sm-notebook"><div class="sm-kicker">Une page encore blanche</div><div class="sm-serif">Chaque erreur est une piste.</div><p>Après un quiz, vos réponses incorrectes se retrouveront ici, avec leur correction.</p></div>')
        if st.button("Ouvrir un quiz", type="primary"):
            go_to("Passer un quiz")
        return

    pending = sum(not mistake.resolved for mistake in mistakes)
    left, right = st.columns(2)
    left.metric("À reprendre", pending)
    right.metric("Retrouvées depuis", len(mistakes) - pending)
    st.caption("Une erreur passe dans les réponses retrouvées lorsque vous réussissez cette même question dans un quiz.")

    documents = {mistake.document_id: mistake.document_name for mistake in mistakes}
    doc_id = st.selectbox(
        "Cours", [None, *documents],
        format_func=lambda identifier: "Tous les cours" if identifier is None else f"#{identifier} · {documents[identifier]}",
    )
    scope = st.radio("Dans le carnet", ["À reprendre", "Retrouvées depuis", "Toutes"], horizontal=True)
    visible = [
        mistake for mistake in mistakes
        if (doc_id is None or mistake.document_id == doc_id)
        and (scope == "Toutes" or mistake.resolved == (scope == "Retrouvées depuis"))
    ]
    if not visible:
        st.info("Aucune erreur dans cette sélection.")
        return

    for mistake in visible:
        with st.container(border=True):
            st.caption(f"{mistake.document_name} · {mistake.topic_name} · {mistake.error_count} erreur(s)")
            status = "Retrouvée" if mistake.resolved else "À reprendre"
            style = "sage" if mistake.resolved else "crimson"
            render_html(f'<span class="sm-pill sm-pill-{style}">{status}</span>')
            render_html(f'<div class="sm-question">{html.escape(mistake.statement)}</div>')
            with st.expander("Revenir sur ma réponse"):
                st.caption("Ce que j'avais répondu")
                render_html(f'<div class="sm-answer-wrong">{html.escape(mistake.student_answer)}</div>')
                st.caption("Ce qu'il fallait retrouver")
                render_html(f'<div class="sm-answer-right">{html.escape(mistake.correct_answer)}</div>')
                st.write(mistake.explanation)
                if mistake.source_excerpt:
                    st.caption("Passage associé dans le cours")
                    st.text(mistake.source_excerpt)
            if st.button("Retenter le quiz", key=f"retry_mistake_{mistake.question_id}"):
                st.session_state["retry_quiz"] = {
                    "doc_id": mistake.document_id, "quiz_id": mistake.quiz_id,
                }
                go_to("Passer un quiz")
