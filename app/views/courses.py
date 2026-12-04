import html
import re
import sqlite3
from pathlib import Path

import streamlit as st

from app.styles import render_html, render_stat_strip
from src.config import Settings
from src.models.schemas import SectionSchema, StudySummaryPayload
from src.repository.document_repository import DocumentRepository
from src.repository.notebook_repository import NotebookRepository
from src.services.content_service import ContentService
from src.services.document_service import DocumentError, DocumentService
from src.services.llm_service import LLMError, create_llm_provider


def render_courses_view(
    settings: Settings,
    doc_service: DocumentService,
    content_service: ContentService,
    doc_repo: DocumentRepository,
    max_file_size_mb: int,
) -> None:
    if notice := st.session_state.pop("course_notice", None):
        st.success(notice)
    _render_upload_section(doc_service, content_service, doc_repo, max_file_size_mb)
    st.markdown("")
    _render_document_inspector(settings, doc_repo)


def _render_upload_section(
    doc_service: DocumentService,
    content_service: ContentService,
    doc_repo: DocumentRepository,
    max_file_size_mb: int,
) -> None:
    with st.container(border=True):
        st.subheader("Un nouveau cours sur le bureau")
        st.caption(f"Formats acceptés : PDF (texte), TXT, Markdown · taille max {max_file_size_mb} Mo")

        uploaded = st.file_uploader(
            "Fichier de cours",
            type=["pdf", "txt", "md"],
            label_visibility="collapsed",
        )

        sample_path = Path(__file__).resolve().parents[2] / "data" / "sample_course.md"
        col_import, col_sample = st.columns([2, 1])

        with col_import:
            if uploaded is not None and st.button(
                "Analyser et enregistrer",
                type="primary",
                use_container_width=True,
            ):
                _import_bytes(
                    doc_service,
                    content_service,
                    doc_repo,
                    uploaded.name,
                    uploaded.getvalue(),
                )

        with col_sample:
            if sample_path.exists() and st.button(
                "Charger le cours d'exemple",
                use_container_width=True,
            ):
                _import_bytes(
                    doc_service,
                    content_service,
                    doc_repo,
                    sample_path.name,
                    sample_path.read_bytes(),
                )


def _import_bytes(
    doc_service: DocumentService,
    content_service: ContentService,
    doc_repo: DocumentRepository,
    filename: str,
    data: bytes,
) -> None:
    saved_path: Path | None = None
    try:
        duplicate_id = doc_service.find_duplicate(data, doc_repo.list_documents())
        if duplicate_id is not None:
            st.session_state["selected_doc_id"] = duplicate_id
            st.info("Ce fichier est déjà dans votre bibliothèque, même si son nom a changé.")
            return
        with st.spinner("Extraction du texte et repérage des sections..."):
            saved_path = doc_service.save_uploaded_bytes(filename, data)
            extracted = doc_service.extract_document(saved_path, display_name=filename)
            sections = content_service.build_sections(extracted)
            initial_topics = content_service.extract_initial_topics(sections)
            doc_id = doc_repo.save_processed_document(extracted, sections, initial_topics)

        st.session_state["selected_doc_id"] = doc_id
        st.session_state["course_notice"] = (
            f"Document « {extracted.name} » enregistré ({extracted.page_count} page(s), "
            f"{len(sections)} section(s), {len(initial_topics)} notion(s))."
        )
        st.rerun()
    except (DocumentError, sqlite3.Error, OSError, ValueError) as exc:
        if saved_path:
            try:
                saved_path.unlink(missing_ok=True)
            except OSError:
                pass
        st.error(str(exc) if isinstance(exc, DocumentError) else "Import impossible. Vérifiez le fichier et le stockage local.")


def _render_document_inspector(settings: Settings, doc_repo: DocumentRepository) -> None:
    st.subheader("Bibliothèque")
    documents = doc_repo.list_documents()

    if not documents:
        st.info("Votre bibliothèque est encore vide. Déposez un de vos cours, ou ouvrez le cours d’exemple pour essayer.")
        return

    search = st.text_input("Rechercher un cours", placeholder="Retrouver un cours par son nom…").strip().casefold()
    documents = [doc for doc in documents if search in doc.name.casefold()]
    if not documents:
        st.info("Aucun cours ne correspond à cette recherche.")
        return

    name_counts: dict[str, int] = {}
    for doc in documents:
        name_counts[doc.name] = name_counts.get(doc.name, 0) + 1

    doc_by_id = {doc.id: doc for doc in documents}
    doc_options = {
        doc.id: (
            f"#{doc.id} — {doc.name} ({doc.char_count:,} car.)"
            if name_counts[doc.name] > 1
            else f"{doc.name} ({doc.char_count:,} car.)"
        )
        for doc in documents
    }
    default_id = st.session_state.get("selected_doc_id")
    option_ids = list(doc_options.keys())
    default_index = option_ids.index(default_id) if default_id in option_ids else 0

    col_select, col_delete = st.columns([4, 1])
    with col_select:
        selected_id = st.selectbox(
            "Cours sélectionné",
            options=option_ids,
            index=default_index,
            format_func=lambda doc_id: doc_options[doc_id],
        )
    with col_delete:
        st.write("")
        st.write("")
        with st.popover("Supprimer"):
            st.warning("Cette action efface aussi les quiz et résultats associés.")
            if st.button("Confirmer la suppression", key=f"delete_doc_{selected_id}"):
                doc_repo.delete_document(selected_id, remove_file=True)
                st.session_state.pop("selected_doc_id", None)
                st.rerun()

    selected_doc = doc_by_id[selected_id]
    sections = doc_repo.get_sections(selected_id)
    topics = doc_repo.get_topics(selected_id)

    page_numbers = [
        p for s in sections for p in (s.page_start, s.page_end) if p is not None
    ]
    total_pages = max(page_numbers) if page_numbers else 1

    render_stat_strip(
        [
            ("Pages", str(total_pages), "Document source"),
            ("Volume", f"{selected_doc.char_count:,}", "Caractères extraits"),
            ("Sections", str(len(sections)), "Blocs structurés"),
            ("Notions", str(len(topics)), "Thèmes suivis"),
        ]
    )

    tab_sections, tab_topics, tab_summary, tab_notes = st.tabs(
        [f"Sections ({len(sections)})", f"Notions ({len(topics)})", "Fiche de synthèse", "Dans les marges"]
    )

    with tab_sections:
        search_query = st.text_input(
            "Filtrer les sections",
            placeholder="Rechercher un mot-clé dans le cours...",
            key=f"search_sections_{selected_id}",
            label_visibility="collapsed",
        ).strip().casefold()

        visible_sections = [
            sec
            for sec in sections
            if not search_query
            or search_query in sec.title.casefold()
            or search_query in sec.content.casefold()
        ]

        if not visible_sections:
            st.info("Aucune section ne correspond à cette recherche.")

        for section in visible_sections:
            page_info = ""
            if section.page_start and section.page_end:
                page_info = (
                    f" · p. {section.page_start}"
                    if section.page_start == section.page_end
                    else f" · p. {section.page_start}-{section.page_end}"
                )
            clean_title = re.sub(
                r"^\s*\d+(?:\.\d+)*\s*[\.\)\-:]\s*", "", section.title
            ).strip()
            header = f"{section.order_index}. {clean_title or section.title}{page_info} ({len(section.content)} car.)"
            with st.expander(header, expanded=(section.order_index == 1 and not search_query)):
                preview = section.content[:2000]
                if len(section.content) > 2000:
                    preview += "\n\n[... aperçu tronqué ...]"
                st.text(preview)

    with tab_topics:
        if topics:
            chips = "".join(
                f'<span class="sm-chip">{html.escape(topic.name)}</span>'
                for topic in topics
            )
            render_html(f'<div class="sm-chip-list">{chips}</div>')

        with st.form(key=f"add_topic_form_{selected_id}", clear_on_submit=True):
            col_input, col_btn = st.columns([4, 1])
            with col_input:
                new_topic = st.text_input(
                    "Nouvelle notion",
                    placeholder="Ajouter une notion (ex : Descente de gradient)",
                    label_visibility="collapsed",
                )
            with col_btn:
                submitted = st.form_submit_button("Ajouter", use_container_width=True)
            if submitted and new_topic.strip():
                try:
                    created_id = doc_repo.add_topic(selected_id, new_topic)
                    if created_id is None:
                        st.warning("Cette notion existe déjà pour ce document.")
                    else:
                        st.rerun()
                except ValueError as exc:
                    st.warning(str(exc))

        if not topics:
            st.info("Aucune notion enregistrée pour ce document.")
        else:
            with st.expander("Gérer / retirer des notions"):
                for topic in topics:
                    col_name, col_del = st.columns([5, 1])
                    col_name.write(topic.name)
                    if col_del.button("Retirer", key=f"del_topic_{topic.id}"):
                        doc_repo.delete_topic(topic.id)
                        st.rerun()

    with tab_summary:
        _render_summary_tab(settings, selected_id, selected_doc.name, sections)

    with tab_notes:
        _render_notes(NotebookRepository(doc_repo.db), sections, selected_id)


def _render_notes(repository: NotebookRepository, sections: list[SectionSchema], doc_id: int) -> None:
    st.caption("Écrivez avec vos propres mots : un exemple, une question à poser au professeur, un rappel pour plus tard. Ces notes restent locales.")
    by_id = {section.id: section for section in sections if section.id is not None}
    if not by_id:
        st.info("Ce cours ne contient pas encore de chapitre à annoter.")
        return
    section_id = st.selectbox(
        "Dans la marge de quel chapitre ?", list(by_id),
        format_func=lambda identifier: by_id[identifier].title,
        key=f"note_section_{doc_id}",
    )
    with st.form(key=f"note_form_{section_id}"):
        note = st.text_area(
            "Ma note personnelle", value=repository.get_note(section_id),
            max_chars=4000, height=180, placeholder="Avec mes mots, ce que je retiens…",
        )
        st.caption("Enregistrer une note vide efface l’annotation précédente.")
        if st.form_submit_button("Garder dans mes marges", type="primary"):
            repository.save_note(section_id, note)
            st.success("Annotation enregistrée.")


def _render_summary_tab(
    settings: Settings,
    doc_id: int,
    doc_name: str,
    sections: list[SectionSchema],
) -> None:
    section_options: list[int | None] = [None] + [sec.id for sec in sections if sec.id is not None]
    section_labels: dict[int | None, str] = {None: "Tout le document"} | {
        sec.id: f"{sec.order_index}. {sec.title}" for sec in sections if sec.id is not None
    }

    col_scope, col_btn = st.columns([3, 1])
    with col_scope:
        chosen_section_id = st.selectbox(
            "Périmètre de la fiche",
            options=section_options,
            format_func=lambda sid: section_labels[sid],
            key=f"summary_scope_{doc_id}",
        )
    with col_btn:
        st.write("")
        st.write("")
        generate_clicked = st.button(
            "Générer la fiche",
            type="primary",
            use_container_width=True,
            key=f"gen_summary_{doc_id}",
        )

    cache_key = f"summary_cache_{doc_id}_{chosen_section_id}"
    if generate_clicked:
        if chosen_section_id is not None:
            selected = [s for s in sections if s.id == chosen_section_id]
            title = selected[0].title if selected else doc_name
            context = f"{selected[0].title}\n\n{selected[0].content}" if selected else ""
        else:
            title = doc_name
            context = "\n\n".join(f"## {sec.title}\n{sec.content}" for sec in sections)

        try:
            provider = create_llm_provider(settings)
            with st.spinner(f"Rédaction de la fiche via {provider.model_name}..."):
                summary = provider.generate_summary(title=title, context=context)
            st.session_state[cache_key] = summary
        except (LLMError, ValueError) as exc:
            st.error(str(exc))

    summary: StudySummaryPayload | None = st.session_state.get(cache_key)
    if summary is None:
        st.info("Cliquez sur « Générer la fiche » pour obtenir un résumé structuré et téléchargeable.")
        return

    render_html(
        f"""
        <div class="sm-card-focus">
            <div class="sm-kicker" style="margin-bottom:0.35rem;">Fiche de révision</div>
            <div class="sm-serif" style="font-size:1.45rem; font-weight:600;">{html.escape(summary.title)}</div>
            <div style="margin-top:0.6rem; line-height:1.6; color:#2E2A25;">
                {html.escape(summary.overview)}
            </div>
        </div>
        """
    )

    col_pts, col_defs = st.columns(2, gap="large")
    with col_pts:
        points_html = "".join(
            f"<li style='margin-bottom:0.4rem;'>{html.escape(pt)}</li>" for pt in summary.key_points
        )
        render_html(
            f"""
            <div class="sm-card">
                <strong class="sm-serif" style="font-size:1.1rem;">Points essentiels</strong>
                <ul style="margin:0.65rem 0 0 1.1rem; padding:0; color:#2E2A25;">{points_html}</ul>
            </div>
            """
        )

    with col_defs:
        if summary.definitions:
            defs_html = "".join(
                f"<div style='margin-bottom:0.6rem;'><strong>{html.escape(d.term)}</strong> : "
                f"<span style='color:#46403A;'>{html.escape(d.definition)}</span></div>"
                for d in summary.definitions
            )
            render_html(
                f"""
                <div class="sm-card">
                    <strong class="sm-serif" style="font-size:1.1rem;">Définitions clés</strong>
                    <div style="margin-top:0.65rem;">{defs_html}</div>
                </div>
                """
            )

    if summary.common_pitfalls:
        pitfalls_html = "".join(
            f"<li style='margin-bottom:0.35rem;'>{html.escape(p)}</li>"
            for p in summary.common_pitfalls
        )
        render_html(
            f"""
            <div class="sm-card sm-card-ko">
                <strong class="sm-serif" style="font-size:1.05rem;">Pièges fréquents à éviter</strong>
                <ul style="margin:0.55rem 0 0 1.1rem; padding:0; color:#46403A;">{pitfalls_html}</ul>
            </div>
            """
        )

    md_lines = [
        f"# {summary.title}",
        "",
        "## Résumé",
        summary.overview,
        "",
        "## Points essentiels",
        *[f"- {pt}" for pt in summary.key_points],
        "",
    ]
    if summary.definitions:
        md_lines.extend(
            [
                "## Définitions clés",
                *[f"- **{d.term}** : {d.definition}" for d in summary.definitions],
                "",
            ]
        )
    if summary.common_pitfalls:
        md_lines.extend(
            [
                "## Pièges à éviter",
                *[f"- {p}" for p in summary.common_pitfalls],
            ]
        )

    st.download_button(
        label="Télécharger la fiche (.md)",
        data="\n".join(md_lines).encode("utf-8"),
        file_name=f"fiche_{doc_name.rsplit('.', 1)[0]}.md",
        mime="text/markdown",
    )
