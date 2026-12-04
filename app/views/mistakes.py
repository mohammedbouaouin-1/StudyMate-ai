"""Le carnet d'erreurs : comprendre, puis retenter le quiz original."""
import streamlit as st

from app.navigation import go_to
from src.repository.notebook_repository import NotebookRepository


def render_mistakes_view(repository: NotebookRepository) -> None:
    mistakes = repository.list_mistakes()
    if not mistakes:
        st.info("Après un quiz, vos réponses incorrectes se retrouveront ici, avec leur correction.")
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

    if len(visible) > 5:
        page = st.number_input("Page des erreurs", 1, (len(visible) + 4) // 5, key="mistakes_page")
    else:
        page = 1
    for mistake in visible[(page - 1) * 5:page * 5]:
        with st.container(border=True):
            st.caption(f"{mistake.document_name} · {mistake.topic_name} · {mistake.error_count} erreur(s)")
            status = "Retrouvée" if mistake.resolved else "À reprendre"
            st.caption(status)
            st.subheader(mistake.statement)
            with st.expander("Revenir sur ma réponse"):
                st.caption("Ce que j'avais répondu")
                st.error(mistake.student_answer)
                st.caption("Ce qu'il fallait retrouver")
                st.success(mistake.correct_answer)
                st.write(mistake.explanation)
                if mistake.source_excerpt:
                    st.caption("Passage associé dans le cours")
                    st.text(mistake.source_excerpt)
            if st.button("Retenter le quiz", key=f"retry_mistake_{mistake.question_id}"):
                st.session_state["retry_quiz"] = {
                    "doc_id": mistake.document_id, "quiz_id": mistake.quiz_id,
                }
                go_to("Passer un quiz")
