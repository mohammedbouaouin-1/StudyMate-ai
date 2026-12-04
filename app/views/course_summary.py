"""Affiche et exporte la fiche de synthèse d'un cours."""
import html

import streamlit as st

from app.styles import render_html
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
            context, _ = select_course_context(selected, settings.max_context_chars)
        else:
            title = doc_name
            context, _ = select_course_context(sections, settings.max_context_chars)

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
