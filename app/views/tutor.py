import streamlit as st

from src.config import Settings
from src.services.context_selection import fit_rag_passages
from src.models.schemas import RAGAnswerPayload
from src.repository.document_repository import DocumentRepository
from src.services.llm_service import LLMError, create_llm_provider
from src.services.retrieval_service import RetrievalService
from src.services.source_validation import validate_citations


def render_tutor_view(settings: Settings, doc_repo: DocumentRepository) -> None:
    documents = {doc.id: doc.name for doc in doc_repo.list_documents() if doc.id is not None}
    if not documents:
        st.info("Importez un cours pour commencer à discuter avec le tuteur.")
        return

    if settings.llm_provider.strip().lower() == "mock":
        st.warning("Mode démonstration : les réponses ne proviennent pas d'un véritable modèle IA.")

    left, right = st.columns([3, 1], vertical_alignment="bottom")
    with left:
        doc_id = st.selectbox(
            "Cours de référence", list(documents),
            format_func=lambda identifier: f"#{identifier} — {documents[identifier]}",
        )
    history_key = f"tutor_history_{doc_id}"
    history = st.session_state.setdefault(history_key, [])
    with right:
        if st.button("Effacer", key=f"clear_tutor_{doc_id}", use_container_width=True):
            history.clear()
            st.rerun()

    sections = doc_repo.get_sections(doc_id)
    if not sections:
        st.warning("Ce cours ne contient pas de texte exploitable.")
        return

    if not history:
        with st.chat_message("assistant"):
            st.write("Une phrase du cours vous arrête ? Copiez-la ici, ou expliquez ce que vous n’avez pas compris. Je chercherai le passage avec vous.")

    question = st.chat_input("Qu’est-ce qui vous pose problème dans ce cours ?", max_chars=2000)
    if question and question.strip():
        question = question.strip()
        passages = fit_rag_passages(
            RetrievalService().search(question, sections, top_k=3), settings.max_context_chars
        )
        try:
            if passages:
                provider = create_llm_provider(settings)
                with st.spinner("Recherche et préparation de la réponse…"):
                    pairs = [(p.section_title, p.content) for p in passages]
                    response = validate_citations(provider.answer_question(question, pairs), pairs)
            else:
                response = RAGAnswerPayload(
                    answer="Je n’ai pas trouvé de passage qui corresponde à cette question dans ce cours.",
                    key_takeaway="Essayez le nom d’une notion ou un mot exact du chapitre.",
                    grounded=False,
                )
            history.insert(0, {"question": question, "response": response, "passages": passages})
            del history[30:]
        except (LLMError, ValueError) as exc:
            st.error(str(exc))

    for entry in reversed(history):
        with st.chat_message("user"):
            st.text(entry["question"])
        with st.chat_message("assistant"):
            response = entry["response"]
            st.write(response.answer)
            st.caption("À retenir : " + response.key_takeaway)
            if response.citations:
                st.caption("Sections citées : " + ", ".join(response.citations))
            if not response.grounded:
                st.warning("Réponse non confirmée par le cours.")
            else:
                st.caption("Références présentes dans le cours ; exactitude de la réponse non garantie.")
            passages = entry["passages"]
            if passages:
                with st.expander(f"Passages retrouvés ({len(passages)})"):
                    for passage in passages:
                        st.text(passage.section_title)
                        if passage.page_start is not None:
                            st.caption(f"Section située aux pages {passage.page_start}–{passage.page_end or passage.page_start} (pas la page exacte du passage)")
                        st.caption(f"Similarité lexicale : {passage.score:.1%}")
                        st.text(passage.content)
                    st.caption("La similarité TF-IDF ne mesure pas la fiabilité de la réponse.")
