import html

import streamlit as st

from app.styles import render_html
from src.config import Settings
from src.models.schemas import RAGAnswerPayload
from src.repository.document_repository import DocumentRepository
from src.services.llm_service import LLMError, create_llm_provider
from src.services.retrieval_service import RetrievalService, RetrievedPassage


def render_tutor_view(
    settings: Settings,
    doc_repo: DocumentRepository,
) -> None:
    documents = doc_repo.list_documents()
    if not documents:
        st.info("Importez d'abord un cours dans « Mes cours » pour interroger le tuteur.")
        return

    counts: dict[str, int] = {}
    for doc in documents:
        counts[doc.name] = counts.get(doc.name, 0) + 1
    doc_map = {
        doc.id: f"#{doc.id} — {doc.name}" if counts[doc.name] > 1 else doc.name
        for doc in documents
        if doc.id is not None
    }

    col_doc, col_clear = st.columns([4, 1])
    with col_doc:
        selected_doc_id = st.selectbox(
            "Cours de référence",
            options=list(doc_map.keys()),
            format_func=lambda doc_id: doc_map[doc_id],
            key="tutor_doc_select",
        )

    history_key = f"tutor_history_{selected_doc_id}"
    if history_key not in st.session_state:
        st.session_state[history_key] = []

    with col_clear:
        st.write("")
        st.write("")
        if st.button("Effacer", use_container_width=True, key=f"clear_tutor_{selected_doc_id}"):
            st.session_state[history_key] = []
            st.rerun()

    sections = doc_repo.get_sections(selected_doc_id)
    if not sections:
        st.warning("Ce document ne contient aucune section exploitable.")
        return

    with st.form(key=f"tutor_question_form_{selected_doc_id}", clear_on_submit=True):
        question = st.text_input(
            "Votre question sur le cours",
            placeholder="Ex : Quelle est la différence entre sur-apprentissage et sous-apprentissage ?",
        )
        submitted = st.form_submit_button("Poser la question", type="primary")

    if submitted and question.strip():
        try:
            retriever = RetrievalService()
            passages = retriever.search(query=question.strip(), sections=sections, top_k=3)
            provider = create_llm_provider(settings)
            passage_pairs = [(p.section_title, p.content) for p in passages]
            with st.spinner(f"Recherche dans le cours et réponse via {provider.model_name}..."):
                response = provider.answer_question(question=question.strip(), passages=passage_pairs)

            st.session_state[history_key].insert(
                0,
                {
                    "question": question.strip(),
                    "response": response,
                    "passages": passages,
                },
            )
        except (LLMError, ValueError) as exc:
            st.error(str(exc))

    history = st.session_state[history_key]
    if not history:
        render_html(
            """
            <div class="sm-card-focus">
                <div class="sm-kicker" style="margin-bottom:0.35rem;">Recherche sémantique locale</div>
                <strong>Posez n'importe quelle question sur votre cours.</strong>
                <div class="sm-meta" style="margin-top:0.35rem;">
                    Le moteur TF-IDF retrouve automatiquement les chapitres les plus pertinents
                    puis formule une explication sourcée uniquement dans vos documents.
                </div>
            </div>
            """
        )
        return

    for idx, entry in enumerate(history):
        resp: RAGAnswerPayload = entry["response"]
        passages: list[RetrievedPassage] = entry["passages"]

        pill = (
            '<span class="sm-pill sm-pill-sage">Ancré dans le cours</span>'
            if resp.grounded
            else '<span class="sm-pill sm-pill-ochre">Hors extrait</span>'
        )
        citations_text = ", ".join(resp.citations) if resp.citations else "Aucune section citée"

        render_html(
            f"""
            <div class="sm-card">
                <div style="display:flex; justify-content:space-between; align-items:flex-start; gap:0.75rem; flex-wrap:wrap;">
                    <strong class="sm-serif" style="font-size:1.1rem;">{html.escape(entry["question"])}</strong>
                    {pill}
                </div>
                <div style="margin-top:0.65rem; line-height:1.55; color:#1F1D1A;">
                    {html.escape(resp.answer)}
                </div>
                <div class="sm-excerpt" style="font-style:normal; border-left-color:#2F6F56;">
                    <strong>À retenir :</strong> {html.escape(resp.key_takeaway)}
                </div>
                <div class="sm-meta" style="margin-top:0.55rem;">
                    Sections citées : {html.escape(citations_text)}
                </div>
            </div>
            """
        )

        with st.expander(f"Sources consultées (TF-IDF) — {len(passages)} extrait(s)", expanded=(idx == 0)):
            for passage in passages:
                pct = round(passage.score * 100.0, 1)
                page_txt = ""
                if passage.page_start and passage.page_end:
                    page_txt = (
                        f" · p. {passage.page_start}"
                        if passage.page_start == passage.page_end
                        else f" · p. {passage.page_start}-{passage.page_end}"
                    )
                st.markdown(
                    f"**{passage.section_title}**{page_txt} — similarité TF-IDF : `{pct:.1f} %`"
                )
                preview = passage.content[:650]
                if len(passage.content) > 650:
                    preview += " [...]"
                st.caption(preview)
