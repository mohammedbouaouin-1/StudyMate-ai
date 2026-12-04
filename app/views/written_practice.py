"""Rappel écrit, sans note automatique ni appel à un modèle."""
import streamlit as st

from app.course_labels import document_labels
from src.repository.document_repository import DocumentRepository
from src.repository.quiz_repository import QuizRepository


def render_written_practice(doc_repo: DocumentRepository, quiz_repo: QuizRepository):
    st.caption("Répondez avec vos propres mots, puis comparez avec la réponse et le cours.")
    labels = document_labels(doc_repo)
    if not labels:
        st.info("Importez d'abord un cours.")
        return
    doc_id = st.selectbox("Cours", list(labels), format_func=labels.get, key="written_doc")
    cards = quiz_repo.get_flashcards_for_document(doc_id)
    if not cards:
        st.info("Générez un quiz pour obtenir des questions de rappel.")
        return
    st.info("Les questions sont issues des quiz existants, mais les choix ne sont pas affichés. La correction est une auto-évaluation.")
    by_id = {card.id: card for card in cards}
    identifier = st.selectbox("Question", list(by_id), format_func=lambda i: by_id[i].statement)
    card = by_id[identifier]
    quiz = next((q for q in quiz_repo.list_quizzes_for_document(doc_id) if q.id == card.quiz_id), None)
    if quiz and quiz.model_name.startswith("mock"):
        st.warning("Question fictive du mode démonstration.")
    answer = st.text_area("Votre réponse", key=f"written_{identifier}", max_chars=3000)
    if st.button("Comparer ma réponse", disabled=not answer.strip(), type="primary"):
        st.session_state[f"written_feedback_{identifier}"] = answer
    if st.session_state.get(f"written_feedback_{identifier}") == answer and answer.strip():
        st.subheader("Éléments de correction")
        st.write(card.correct_answer)
        st.write(card.explanation)
        if card.source_excerpt:
            with st.expander("Extrait du cours"):
                st.text(card.source_excerpt)
        st.caption("Comparez les idées essentielles, sans exiger les mêmes mots. Aucune note n'est enregistrée.")
