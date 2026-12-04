import sys
from pathlib import Path

import streamlit as st

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from app.styles import LOGO_SVG, inject_styles, render_html, render_page_header
from app.views.analytics import render_analytics_view
from app.views.courses import render_courses_view
from app.views.dashboard import render_dashboard_view
from app.views.flashcards import render_flashcards_view
from app.views.planning import render_planning_view
from app.views.quiz import render_quiz_generator, render_quiz_runner
from app.views.settings import render_settings_view
from app.views.tutor import render_tutor_view
from src.config import Settings, get_settings
from src.repository.attempt_repository import AttemptRepository
from src.repository.database import Database
from src.repository.document_repository import DocumentRepository
from src.repository.quiz_repository import QuizRepository
from src.services.analytics_service import AnalyticsService
from src.services.content_service import ContentService
from src.services.document_service import DocumentService
from src.services.recommendation_service import RecommendationService

st.set_page_config(page_title="StudyMate AI", layout="wide")

PAGES: dict[str, tuple[str, str, str]] = {
    "Accueil": (
        "Carnet d'étude",
        "Bonjour, prêt à réviser ?",
        "Retrouvez vos priorités du jour, vos cours et vos dernières sessions en un coup d'œil.",
    ),
    "Mes cours": (
        "Bibliothèque",
        "Vos supports de cours",
        "Importez vos PDF ou notes, parcourez les chapitres et affinez vos notions.",
    ),
    "Tuteur IA": (
        "RAG · Recherche lexicale",
        "Tuteur de cours",
        "Posez vos questions librement et obtenez des réponses sourcées dans vos supports.",
    ),
    "Générer un quiz": (
        "Atelier",
        "Créer un quiz sur mesure",
        "Générez des questions ciblées et ancrées dans les extraits de vos documents.",
    ),
    "Passer un quiz": (
        "Entraînement",
        "Session de quiz",
        "Répondez à votre rythme et recevez une correction claire et commentée.",
    ),
    "Fiches de révision": (
        "Mémorisation",
        "Fiches de révision",
        "Révisez en mode recto / verso à partir des questions déjà enregistrées.",
    ),
    "Planning": (
        "Organisation",
        "Mon planning de révision",
        "Retrouvez les notions et fiches à revoir cette semaine.",
    ),
    "Suivi & ML": (
        "Analytique",
        "Suivi et modèles ML",
        "Visualisez votre maîtrise par notion et comparez les approches de recommandation.",
    ),
    "Paramètres": (
        "Configuration",
        "Paramètres et confidentialité",
        "Comprenez le mode IA actif et le stockage de vos données.",
    ),
}


def _active_model_name(settings: Settings) -> str | None:
    provider = settings.llm_provider.strip().lower()
    if provider == "gemini":
        return settings.gemini_model
    if provider == "ollama":
        return settings.ollama_model
    return None


def main() -> None:
    inject_styles()

    settings = get_settings()
    db = Database(settings.database_path)
    db.initialize()

    doc_service = DocumentService(
        upload_dir=settings.upload_dir,
        max_file_size_mb=settings.max_file_size_mb,
    )
    content_service = ContentService(max_section_chars=4000, chunk_overlap=300)
    doc_repo = DocumentRepository(db)
    quiz_repo = QuizRepository(db)
    attempt_repo = AttemptRepository(db)
    analytics_service = AnalyticsService(db=db)
    recommender = RecommendationService()

    if st.session_state.get("current_page") not in PAGES:
        st.session_state["current_page"] = "Accueil"

    current_page: str = st.session_state["current_page"]

    with st.sidebar:
        render_html(
            f"""
            <div class="sm-brand">
                <div class="sm-brand-mark">{LOGO_SVG}</div>
                <div>
                    <div class="sm-brand-name">StudyMate</div>
                    <div class="sm-brand-sub">Carnet de révision</div>
                </div>
            </div>
            <div class="sm-section-label">Espace d'étude</div>
            """
        )
        for page_name in PAGES:
            is_active = page_name == current_page
            if (
                st.button(
                    page_name,
                    key=f"nav_{page_name}",
                    type="primary" if is_active else "secondary",
                    use_container_width=True,
                )
                and not is_active
            ):
                st.session_state["current_page"] = page_name
                st.rerun()

        sidebar_footer = st.container()

    kicker, title, subtitle = PAGES[current_page]
    render_page_header(kicker, title, subtitle, settings.llm_provider, _active_model_name(settings))

    if settings.llm_provider.strip().lower() == "gemini" and current_page in {"Tuteur IA", "Générer un quiz", "Mes cours", "Suivi & ML"}:
        st.caption("Confidentialité : les extraits nécessaires à la génération IA sont envoyés à Google Gemini.")

    if current_page == "Accueil":
        render_dashboard_view(doc_repo, attempt_repo, analytics_service, recommender)
    elif current_page == "Mes cours":
        render_courses_view(
            settings, doc_service, content_service, doc_repo, settings.max_file_size_mb
        )
    elif current_page == "Tuteur IA":
        render_tutor_view(settings, doc_repo)
    elif current_page == "Générer un quiz":
        render_quiz_generator(settings, doc_repo, quiz_repo, attempt_repo)
    elif current_page == "Passer un quiz":
        render_quiz_runner(settings, doc_repo, quiz_repo, attempt_repo)
    elif current_page == "Fiches de révision":
        render_flashcards_view(doc_repo, quiz_repo)
    elif current_page == "Planning":
        render_planning_view(doc_repo, quiz_repo, analytics_service)
    elif current_page == "Suivi & ML":
        render_analytics_view(
            settings, doc_repo, quiz_repo, attempt_repo, analytics_service, recommender
        )

    elif current_page == "Paramètres":
        render_settings_view(settings)

    totals = doc_repo.count_totals()
    attempts_count = len(attempt_repo.list_attempts())
    with sidebar_footer:
        render_html(
            f"""
            <div class="sm-section-label" style="margin-top:1.35rem;">En bref</div>
            <div class="sm-sidebar-stats">
                <div class="sm-mini-stat">
                    <div class="sm-mini-stat-val">{totals['documents']}</div>
                    <div class="sm-mini-stat-lbl">Cours</div>
                </div>
                <div class="sm-mini-stat">
                    <div class="sm-mini-stat-val">{totals['topics']}</div>
                    <div class="sm-mini-stat-lbl">Notions</div>
                </div>
                <div class="sm-mini-stat">
                    <div class="sm-mini-stat-val">{totals['quizzes']}</div>
                    <div class="sm-mini-stat-lbl">Quiz</div>
                </div>
                <div class="sm-mini-stat">
                    <div class="sm-mini-stat-val">{attempts_count}</div>
                    <div class="sm-mini-stat-lbl">Sessions</div>
                </div>
            </div>
            """
        )
        st.caption("Données locales · SQLite")


if __name__ == "__main__":
    main()
