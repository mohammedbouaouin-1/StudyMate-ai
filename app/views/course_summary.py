"""Affiche et exporte la fiche de synthèse d'un cours."""
import streamlit as st

from src.config import Settings
from src.models.schemas import SectionSchema, StudySummaryPayload
from src.services.context_selection import select_course_context
from src.services.llm_service import LLMError, create_llm_provider


def render_summary_tab(
    settings: Settings,
    doc_id: int,
    doc_name: str,
    sections: list[SectionSchema],
) -> None:
    if settings.llm_provider.strip().lower() == "mock":
        st.caption("Mode démonstration : cette synthèse est un exemple, pas une analyse IA réelle.")
    section_labels: dict[int | None, str] = {None: "Tout le document"} | {
        sec.id: f"{sec.order_index}. {sec.title}" for sec in sections if sec.id is not None
    }

    col_scope, col_btn = st.columns([3, 1], vertical_alignment="bottom")
    with col_scope:
        chosen_section_id = st.selectbox(
            "Périmètre de la fiche",
            options=list(section_labels),
            format_func=lambda sid: section_labels[sid],
            key=f"summary_scope_{doc_id}",
        )
    with col_btn:
        generate_clicked = st.button(
            "Générer la fiche",
            type="primary",
            use_container_width=True,
            key=f"gen_summary_{doc_id}",
        )

    cache_key = f"summary_cache_{doc_id}_{chosen_section_id}"
    if generate_clicked:
        selected = sections
        title = doc_name
        if chosen_section_id is not None:
            selected = [section for section in sections if section.id == chosen_section_id]
            if selected:
                title = selected[0].title
        context, _ = select_course_context(selected, settings.max_context_chars)

        try:
            if not context.strip():
                raise ValueError("Ce cours ne contient pas de texte exploitable.")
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

    with st.container(border=True):
        st.subheader(summary.title)
        st.write(summary.overview)

    left, right = st.columns(2)
    with left:
        st.subheader("Points essentiels")
        for point in summary.key_points:
            st.write("•", point)
    with right:
        if summary.definitions:
            st.subheader("Définitions clés")
            for definition in summary.definitions:
                st.text(definition.term)
                st.write(definition.definition)

    if summary.common_pitfalls:
        with st.expander("Pièges fréquents à éviter"):
            for pitfall in summary.common_pitfalls:
                st.write("•", pitfall)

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
