"""Menu du carnet et textes des pages, indépendants de la logique métier."""
import streamlit as st

from app.styles import LOGO_SVG, render_html

PAGES: dict[str, tuple[str, str, str]] = {
    "Accueil": (
        "Carnet d'étude",
        "À mon bureau",
        "Les cours ouverts, les notions à reprendre et le chemin déjà parcouru.",
    ),
    "Mes cours": (
        "Bibliothèque",
        "Mes cours, mes repères",
        "Retrouvez vos notes, feuilletez les chapitres et repérez ce qui mérite un détour.",
    ),
    "Tuteur IA": (
        "Dans les marges du cours",
        "Une question au cours",
        "Une définition qui résiste ? Une formule mal comprise ? Revenons au texte ensemble.",
    ),
    "Générer un quiz": (
        "Atelier",
        "Fermer le cours, ouvrir le quiz",
        "Choisissez un chapitre ou une notion à travailler, puis essayez de répondre sans vos notes.",
    ),
    "Passer un quiz": (
        "Entraînement",
        "À vous de jouer",
        "Prenez le temps de réfléchir. Les explications arrivent après la dernière réponse.",
    ),
    "Fiches de révision": (
        "Cartes de poche",
        "Les fiches à retourner",
        "Essayez de retrouver la réponse avant de retourner la fiche.",
    ),
    "Carnet d’erreurs": (
        "Les ratures utiles",
        "Ce que mes erreurs m’apprennent",
        "Reprenez une réponse qui vous a échappé, puis tentez de la retrouver sans aide.",
    ),
    "Rendez-vous": (
        "Quelques minutes pour le cours",
        "Mon rendez-vous avec le cours",
        "Revenez sur ce qui mérite votre attention, le temps d’une courte séance.",
    ),
    "Planning": (
        "Organisation",
        "Les prochains rendez-vous",
        "Un rendez-vous avec chaque notion, au moment où il vaut la peine de la revoir.",
    ),
    "Fil des connaissances": (
        "Le cours, vu d’ensemble",
        "Le fil des connaissances",
        "Explorez les chapitres et repérez les notions qui méritent encore un détour.",
    ),
    "Suivi & ML": (
        "Analytique",
        "Ce que je retiens",
        "Regardez vos résultats réels, puis explorez séparément les expériences de Machine Learning.",
    ),
    "Paramètres": (
        "Configuration",
        "Les coulisses du carnet",
        "Ce qui reste sur votre ordinateur et ce que vous partagez avec le modèle IA.",
    ),
}


MENU_GROUPS = [
    ("Mon espace", ["Accueil", "Mes cours", "Tuteur IA"]),
    ("S’entraîner", ["Générer un quiz", "Passer un quiz", "Fiches de révision", "Carnet d’erreurs"]),
    ("S’organiser", ["Rendez-vous", "Planning", "Fil des connaissances"]),
    ("Comprendre", ["Suivi & ML", "Paramètres"]),
]


def go_to(page: str) -> None:
    st.session_state["current_page"] = page
    st.rerun()


def render_sidebar(current_page: str, totals: dict[str, int], attempts_count: int) -> None:
    with st.sidebar:
        render_html(
            f"""
            <div class="sm-brand">
                <div class="sm-brand-mark">{LOGO_SVG}</div>
                <div>
                    <div class="sm-brand-name">StudyMate</div>
                    <div class="sm-brand-sub">Un peu mieux, chaque jour</div>
                </div>
            </div>
            """
        )
        for group_name, pages in MENU_GROUPS:
            render_html(f'<div class="sm-section-label">{group_name}</div>')
            for page_name in pages:
                is_active = page_name == current_page
                if st.button(
                    page_name,
                    key=f"nav_{page_name}",
                    type="primary" if is_active else "secondary",
                    use_container_width=True,
                ) and not is_active:
                    go_to(page_name)

        render_html(
            f'<div class="sm-sidebar-note"><strong>Mon carnet</strong><br>'
            f'{totals["documents"]} cours · {totals["topics"]} notions<br>'
            f'{totals["quizzes"]} quiz · {attempts_count} séances</div>'
        )
        st.caption("Données locales · SQLite")
