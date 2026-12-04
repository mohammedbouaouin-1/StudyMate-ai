import html
from pathlib import Path

import streamlit as st

CSS_PATH = Path(__file__).with_name("assets") / "studymate.css"

LOGO_SVG = (
    '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" '
    'stroke="#352D22" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">'
    '<path d="M5 3h14v18H5zM8 3v18M11 8h5M11 12h5"/>'
    '<path d="m12 16 1.5 1.5L17 14"/>'
    "</svg>"
)


def render_html(markup: str) -> None:
    compact = "\n".join(line.strip() for line in markup.splitlines() if line.strip())
    st.markdown(compact, unsafe_allow_html=True)


def render_question(text: str) -> None:
    render_html(f'<div class="sm-question">{html.escape(text)}</div>')


def inject_styles() -> None:
    css = CSS_PATH.read_text(encoding="utf-8")
    st.markdown(f"<style>{css}</style>", unsafe_allow_html=True)


def render_page_header(
    kicker: str,
    title: str,
    subtitle: str,
    provider: str,
    model_name: str | None = None,
) -> None:
    is_mock = provider.strip().lower() == "mock"
    if is_mock:
        pill_cls, dot_cls, label = "sm-pill-mock", "sm-dot-ochre", "Mode démonstration"
    else:
        pill_cls, dot_cls = "sm-pill-live", "sm-dot-sage"
        label = f"{provider.capitalize()} · {model_name}" if model_name else provider.capitalize()

    render_html(
        f"""
        <div class="sm-header">
            <div>
                <div class="sm-kicker">{html.escape(kicker)}</div>
                <h1 class="sm-title">{html.escape(title)}</h1>
                <p class="sm-subtitle">{html.escape(subtitle)}</p>
            </div>
            <span class="sm-pill {pill_cls}">
                <span class="sm-dot {dot_cls}"></span>
                {html.escape(label)}
            </span>
        </div>
        """
    )


def render_stat_strip(items: list[tuple[str, str, str]]) -> None:
    cells = []
    for label, value, note in items:
        cell = (
            f'<div class="sm-stat-cell">'
            f'<div class="sm-stat-label">{html.escape(label)}</div>'
            f'<div class="sm-stat-value">{html.escape(value)}</div>'
            f'<div class="sm-stat-note">{html.escape(note)}</div>'
            f'</div>'
        )
        cells.append(cell)
    render_html(f'<div class="sm-stat-strip">{"".join(cells)}</div>')


def priority_pill_html(priority_score: float, status: str) -> str:
    if status == "non_evaluee":
        return '<span class="sm-pill sm-pill-accent">À découvrir</span>'
    if priority_score >= 0.6:
        return '<span class="sm-pill sm-pill-crimson">Prioritaire</span>'
    if priority_score >= 0.35:
        return '<span class="sm-pill sm-pill-ochre">À consolider</span>'
    return '<span class="sm-pill sm-pill-sage">Acquis</span>'
