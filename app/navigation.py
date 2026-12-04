"""Six espaces, avec des sous-pages affichées seulement si nécessaire."""
import streamlit as st

GROUPS = {
    "Accueil": ["Accueil"],
    "Mes cours": ["Mes cours"],
    "Apprendre": ["Tuteur IA", "Fil des connaissances"],
    "S’entraîner": ["Générer un quiz", "Passer un quiz", "Examen blanc", "Réponse libre"],
    "Réviser": ["Rendez-vous", "Fiches de révision", "Carnet d’erreurs", "Planning"],
    "Ma progression": ["Suivi & ML", "Bilan hebdomadaire"],
    "Paramètres": ["Paramètres"],
}
PAGES = {page for pages in GROUPS.values() for page in pages}


def go_to(page: str) -> None:
    st.session_state["current_page"] = page
    st.rerun()


def render_sidebar(current_page: str) -> None:
    with st.sidebar:
        st.title("StudyMate")
        st.caption("Mon espace de révision")
        for label, pages in GROUPS.items():
            active = current_page in pages
            if st.button(label, key=f"nav_{label}",
                         type="primary" if active else "secondary",
                         use_container_width=True) and not active:
                go_to(pages[0])
        st.divider()
        st.caption("Données locales · SQLite")


def render_section_menu(current_page: str) -> None:
    for label, pages in GROUPS.items():
        if current_page not in pages:
            continue
        if len(pages) > 1:
            st.caption(label)
            columns = st.columns(len(pages))
            for column, page in zip(columns, pages):
                if column.button(page, key=f"section_{page}",
                                 type="primary" if current_page == page else "secondary",
                                 use_container_width=True) and current_page != page:
                    go_to(page)
        return
