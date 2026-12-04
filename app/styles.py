import html

import streamlit as st

CUSTOM_CSS = """
<style>

:root {
    --bg-paper: #F5F7FB;
    --bg-surface: #FFFFFF;
    --bg-subtle: #EDF2FA;
    --ink: #17243B;
    --ink-muted: #52627B;
    --ink-soft: #65748B;
    --border: #DCE4F0;
    --border-strong: #C4D0E3;
    --accent: #3659C9;
    --accent-hover: #2746AA;
    --accent-soft: #E6EDFF;
    --sage: #2F6F56;
    --sage-soft: #EDF5F1;
    --ochre: #B5791E;
    --ochre-soft: #FDF5E6;
    --crimson: #B83B3B;
    --crimson-soft: #FCEEEE;
}

html, body, [class*="css"] {
    font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
    color: var(--ink);
}

/* Suppression du chrome Streamlit */
#MainMenu {visibility: hidden;}
footer {visibility: hidden;}
[data-testid="stDeployButton"],
[data-testid="stAppDeployButton"],
.stAppDeployButton {display: none !important;}

.stApp {
    background-color: var(--bg-paper);
}

.block-container {
    padding-top: 3.25rem;
    padding-bottom: 4rem;
    max-width: 1200px;
}

h1, h2, h3, .sm-serif {
    font-family: 'Segoe UI', Arial, sans-serif !important;
    color: var(--ink);
    letter-spacing: -0.02em;
}

/* En-tête éditorial léger */
.sm-header {
    display: flex;
    justify-content: space-between;
    align-items: flex-end;
    gap: 1.5rem;
    padding-bottom: 1.25rem;
    margin-bottom: 1.75rem;
    border-bottom: 1px solid var(--border);
    flex-wrap: wrap;
}
.sm-kicker {
    font-size: 0.74rem;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.1em;
    color: var(--accent);
    margin-bottom: 0.3rem;
}
.sm-title {
    font-family: 'Segoe UI', Arial, sans-serif;
    font-size: 2.05rem;
    font-weight: 600;
    color: var(--ink);
    line-height: 1.15;
    margin: 0;
}
.sm-subtitle {
    font-size: 0.95rem;
    color: var(--ink-muted);
    margin: 0.35rem 0 0 0;
}

/* Pilules et statuts discrets */
.sm-pill {
    display: inline-flex;
    align-items: center;
    gap: 0.42rem;
    padding: 0.3rem 0.78rem;
    border-radius: 999px;
    font-size: 0.78rem;
    font-weight: 600;
    white-space: nowrap;
}
.sm-pill-live { background: var(--sage-soft); color: var(--sage); border: 1px solid #CBE3D7; }
.sm-pill-mock { background: var(--ochre-soft); color: var(--ochre); border: 1px solid #EED9B3; }
.sm-pill-accent { background: var(--accent-soft); color: var(--accent); }
.sm-pill-sage { background: var(--sage-soft); color: var(--sage); }
.sm-pill-ochre { background: var(--ochre-soft); color: var(--ochre); }
.sm-pill-crimson { background: var(--crimson-soft); color: var(--crimson); }
.sm-pill-stone { background: var(--bg-subtle); color: var(--ink-muted); }

.sm-dot {
    width: 7px;
    height: 7px;
    border-radius: 50%;
    display: inline-block;
}
.sm-dot-sage { background: var(--sage); }
.sm-dot-ochre { background: var(--ochre); }

/* Barre latérale chaleureuse et épurée */
[data-testid="stSidebar"] {
    background-color: #EDF2FA;
    border-right: 1px solid var(--border);
}
[data-testid="stSidebar"] .block-container {
    padding-top: 1.4rem;
}
.sm-brand {
    display: flex;
    align-items: center;
    gap: 0.7rem;
    padding-bottom: 1.15rem;
    margin-bottom: 1rem;
    border-bottom: 1px solid var(--border);
}
.sm-brand-mark {
    width: 34px;
    height: 34px;
    border-radius: 9px;
    background: var(--accent);
    color: #FFFFFF;
    display: flex;
    align-items: center;
    justify-content: center;
    flex-shrink: 0;
}
.sm-brand-name {
    font-family: 'Segoe UI', Arial, sans-serif;
    font-size: 1.18rem;
    font-weight: 600;
    color: var(--ink);
    line-height: 1.1;
}
.sm-brand-sub {
    font-size: 0.74rem;
    color: var(--ink-muted);
}
.sm-section-label {
    font-size: 0.69rem;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.1em;
    color: var(--ink-soft);
    margin: 0.9rem 0 0.45rem 0.25rem;
}

/* Boutons de navigation dans la barre latérale */
[data-testid="stSidebar"] .stButton > button {
    width: 100%;
    justify-content: flex-start !important;
    text-align: left !important;
    border-radius: 10px;
    padding: 0.52rem 0.85rem;
    font-size: 0.9rem;
    font-weight: 500;
    border: 1px solid transparent;
    box-shadow: none !important;
    transition: background-color 0.15s ease, color 0.15s ease;
}
[data-testid="stSidebar"] .stButton > button[kind="secondary"] {
    background: transparent;
    color: #46403A;
}
[data-testid="stSidebar"] .stButton > button[kind="secondary"]:hover {
    background: #DCE6FF;
    color: var(--ink);
}
[data-testid="stSidebar"] .stButton > button[kind="primary"] {
    background: #FFFFFF;
    color: var(--accent);
    border-color: var(--border);
    font-weight: 600;
    box-shadow: 0 1px 3px rgba(31, 29, 26, 0.05) !important;
}
[data-testid="stSidebar"] .stButton > button[kind="primary"]:hover {
    background: #FFFFFF;
    color: var(--accent-hover);
}

.sm-sidebar-stats {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 0.55rem;
    margin-top: 0.5rem;
}
.sm-mini-stat {
    background: rgba(255, 255, 255, 0.72);
    border: 1px solid var(--border);
    border-radius: 10px;
    padding: 0.6rem 0.75rem;
}
.sm-mini-stat-val {
    font-family: 'Segoe UI', Arial, sans-serif;
    font-size: 1.25rem;
    font-weight: 600;
    color: var(--ink);
    line-height: 1.1;
}
.sm-mini-stat-lbl {
    font-size: 0.72rem;
    color: var(--ink-muted);
    margin-top: 0.15rem;
}

/* Bandeau de statistiques unifié */
.sm-stat-strip {
    background: var(--bg-surface);
    border: 1px solid var(--border);
    border-radius: 16px;
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    margin-bottom: 1.75rem;
    overflow: hidden;
    box-shadow: 0 2px 10px rgba(31, 29, 26, 0.03);
}
@media (max-width: 820px) {
    .sm-stat-strip { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}
.sm-stat-cell {
    padding: 1.15rem 1.35rem;
    border-right: 1px solid var(--border);
}
.sm-stat-cell:last-child {
    border-right: none;
}
.sm-stat-label {
    font-size: 0.73rem;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.07em;
    color: var(--ink-soft);
}
.sm-stat-value {
    font-family: 'Segoe UI', Arial, sans-serif;
    font-size: 1.9rem;
    font-weight: 600;
    color: var(--ink);
    line-height: 1.15;
    margin-top: 0.3rem;
}
.sm-stat-note {
    font-size: 0.8rem;
    color: var(--ink-muted);
    margin-top: 0.25rem;
}

/* Cartes éditoriales épurées */
.sm-card {
    background: var(--bg-surface);
    border: 1px solid var(--border);
    border-radius: 14px;
    padding: 1.2rem 1.4rem;
    margin-bottom: 0.85rem;
    box-shadow: 0 1px 4px rgba(31, 29, 26, 0.025);
}
.sm-card-focus {
    background: linear-gradient(135deg, #FFFFFF 0%, #E6EDFF 100%);
    border: 1px solid #D4E0FF;
    border-radius: 16px;
    padding: 1.45rem 1.6rem;
    margin-bottom: 1rem;
}
.sm-card-ok { border-left: 3px solid var(--sage); }
.sm-card-ko { border-left: 3px solid var(--crimson); }

.sm-meta {
    font-size: 0.82rem;
    color: var(--ink-muted);
    margin-top: 0.25rem;
}
.sm-excerpt {
    font-size: 0.85rem;
    color: #575049;
    background: var(--bg-paper);
    border-left: 2.5px solid var(--border-strong);
    padding: 0.6rem 0.9rem;
    border-radius: 0 8px 8px 0;
    margin-top: 0.65rem;
    font-style: italic;
}

/* Choix QCM tactiles */
.stMain [data-testid="stRadio"] > div {
    gap: 0.5rem;
}
.stMain [data-testid="stRadio"] label {
    background: #FFFFFF;
    border: 1px solid var(--border);
    border-radius: 11px;
    padding: 0.8rem 1.05rem;
    width: 100%;
    transition: all 0.15s ease;
    cursor: pointer;
}
.stMain [data-testid="stRadio"] label:hover {
    border-color: #A5B9EF;
    background: #F5F7FB;
}
.stMain [data-testid="stRadio"] label:has(input:checked) {
    border-color: var(--accent);
    background: var(--accent-soft);
}

/* Zone d'upload douce */
[data-testid="stFileUploaderDropzone"] {
    background: #FFFFFF;
    border: 1.5px dashed var(--border-strong);
    border-radius: 14px;
    padding: 1.35rem;
}
[data-testid="stFileUploaderDropzone"]:hover {
    border-color: var(--accent);
    background: var(--accent-soft);
}

/* Onglets épurés */
.stTabs [data-baseweb="tab-list"] {
    gap: 1.4rem;
    border-bottom: 1px solid var(--border);
    background: transparent;
    padding-bottom: 0;
    margin-bottom: 1.25rem;
}
.stTabs [data-baseweb="tab"] {
    background: transparent !important;
    padding: 0.55rem 0.15rem !important;
    font-weight: 500;
    color: var(--ink-muted);
    border-radius: 0 !important;
}
.stTabs [aria-selected="true"] {
    color: var(--ink) !important;
    font-weight: 700;
    border-bottom: 2px solid var(--accent) !important;
}
.stTabs [data-baseweb="tab-highlight"] {
    display: none;
}

/* Boutons principaux et secondaires */
.stMain .stButton > button,
.stMain .stFormSubmitButton > button,
.stMain .stDownloadButton > button {
    border-radius: 10px;
    font-weight: 600;
    padding: 0.5rem 1.15rem;
    transition: all 0.15s ease;
}
.stMain .stButton > button[kind="primary"],
.stMain .stFormSubmitButton > button[kind="primary"] {
    background-color: var(--accent);
    border-color: var(--accent);
    color: #FFFFFF;
}
.stMain .stButton > button[kind="primary"]:hover,
.stMain .stFormSubmitButton > button[kind="primary"]:hover {
    background-color: var(--accent-hover);
    border-color: var(--accent-hover);
}

/* Fiche Bristol interactive (Flashcards) */
.sm-bristol {
    background: #FFFFFF;
    border: 1px solid var(--border);
    border-top: 4px solid var(--accent);
    border-radius: 18px;
    padding: 2.6rem 2.4rem;
    min-height: 250px;
    display: flex;
    flex-direction: column;
    justify-content: center;
    box-shadow: 0 14px 36px rgba(31, 29, 26, 0.06);
    margin: 0.9rem 0 1.3rem 0;
}
.sm-bristol-revealed {
    border-top-color: var(--sage);
    background: linear-gradient(180deg, #FFFFFF 0%, #FAFDFB 100%);
}
.sm-bristol-kicker {
    font-size: 0.74rem;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.1em;
    color: var(--ink-soft);
    margin-bottom: 0.9rem;
}
.sm-bristol-question {
    font-family: 'Segoe UI', Arial, sans-serif;
    font-size: 1.45rem;
    font-weight: 500;
    color: var(--ink);
    line-height: 1.4;
}
.sm-bristol-answer {
    margin-top: 1.4rem;
    padding-top: 1.25rem;
    border-top: 1px dashed var(--border-strong);
}
.sm-bristol-answer-title {
    font-size: 1.05rem;
    font-weight: 700;
    color: var(--sage);
    margin-bottom: 0.45rem;
}

/* Bandeau de score */
.sm-score-box {
    border-radius: 16px;
    padding: 1.35rem 1.6rem;
    margin-bottom: 1.2rem;
    display: flex;
    justify-content: space-between;
    align-items: center;
    flex-wrap: wrap;
    gap: 1rem;
}
.sm-score-high { background: var(--sage-soft); border: 1px solid #C5DFD2; color: #1D4A38; }
.sm-score-mid { background: var(--ochre-soft); border: 1px solid #EBD3A6; color: #6B440C; }
.sm-score-low { background: var(--crimson-soft); border: 1px solid #EBC5C5; color: #742222; }

/* Tags notions */
.sm-chip-list {
    display: flex;
    flex-wrap: wrap;
    gap: 0.45rem;
    margin: 0.5rem 0 1.1rem 0;
}
.sm-chip {
    background: var(--bg-subtle);
    color: var(--ink);
    border: 1px solid var(--border);
    border-radius: 999px;
    padding: 0.3rem 0.85rem;
    font-size: 0.83rem;
    font-weight: 500;
}

/* Jauge de progression douce */
.sm-bar-track {
    background: var(--bg-subtle);
    border-radius: 999px;
    height: 9px;
    overflow: hidden;
    margin: 0.6rem 0;
}
.sm-bar-fill {
    height: 100%;
    border-radius: 999px;
    background: linear-gradient(90deg, var(--accent) 0%, var(--sage) 100%);
}

[data-testid="stMetric"] {
    background: var(--bg-surface);
    border: 1px solid var(--border);
    padding: 1rem;
    border-radius: 14px;
}
[data-testid="stButton"] button:focus-visible {
    outline: 3px solid #7394F2;
    outline-offset: 3px;
}
@media (max-width: 640px) {
    .block-container { padding: 1rem .85rem 2rem; }
    .sm-title { font-size: 1.65rem; }
}
</style>
"""

LOGO_SVG = (
    '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" '
    'stroke="#FFFFFF" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">'
    '<path d="M4 19.5v-15A2.5 2.5 0 0 1 6.5 2H20v20H6.5a2.5 2.5 0 0 1 0-5H20"/>'
    "</svg>"
)


def render_html(markup: str) -> None:
    compact = "\n".join(line.strip() for line in markup.splitlines() if line.strip())
    st.markdown(compact, unsafe_allow_html=True)


def inject_styles() -> None:
    st.markdown(CUSTOM_CSS, unsafe_allow_html=True)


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
    cells = [
        (
            f'<div class="sm-stat-cell">'
            f'<div class="sm-stat-label">{html.escape(label)}</div>'
            f'<div class="sm-stat-value">{html.escape(value)}</div>'
            f'<div class="sm-stat-note">{html.escape(note)}</div>'
            f"</div>"
        )
        for label, value, note in items
    ]
    render_html(f'<div class="sm-stat-strip">{"".join(cells)}</div>')


def priority_pill_html(priority_score: float, status: str) -> str:
    if status == "non_evaluee":
        return '<span class="sm-pill sm-pill-accent">À découvrir</span>'
    if priority_score >= 0.6:
        return '<span class="sm-pill sm-pill-crimson">Prioritaire</span>'
    if priority_score >= 0.35:
        return '<span class="sm-pill sm-pill-ochre">À consolider</span>'
    return '<span class="sm-pill sm-pill-sage">Acquis</span>'
