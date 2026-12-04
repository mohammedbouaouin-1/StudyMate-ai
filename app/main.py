"""Point d’entrée : configuration, stockage et affichage de la page active."""
import sys
from pathlib import Path

import streamlit as st

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from app.navigation import PAGES, render_sidebar
from app.views.analytics import render_analytics_view
from app.views.courses import render_courses_view
from app.views.dashboard import render_dashboard_view
from app.views.flashcards import render_flashcards_view
from app.views.knowledge_map import render_knowledge_map
from app.views.mistakes import render_mistakes_view
from app.views.planning import render_planning_view
from app.views.quiz import render_quiz_generator
from app.views.quiz_runner import render_quiz_runner
from app.views.revision_session import render_revision_session
from app.views.settings import render_settings_view
from app.views.tutor import render_tutor_view
from src.config import Settings, get_settings
from src.repository.attempt_repository import AttemptRepository
from src.repository.database import Database
from src.repository.document_repository import DocumentRepository
from src.repository.notebook_repository import NotebookRepository
from src.repository.quiz_repository import QuizRepository
from src.services.analytics_service import AnalyticsService
from src.services.content_service import ContentService
from src.services.document_service import DocumentService
from src.services.recommendation_service import RecommendationService

st.set_page_config(page_title="StudyMate AI", layout="wide")


def _active_model_name(settings: Settings) -> str | None:
    provider = settings.llm_provider.strip().lower()
    if provider == "gemini":
        return settings.gemini_model
    if provider == "ollama":
        return settings.ollama_model
    return None


def main() -> None:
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

    render_sidebar(current_page, doc_repo.count_totals(), attempt_repo.count_attempts())

    kicker, title, subtitle = PAGES[current_page]
    st.caption(kicker)
    st.title(title)
    st.write(subtitle)
    model = _active_model_name(settings)
    if settings.llm_provider == "mock":
        st.caption("Mode démonstration")
    else:
        st.caption(f"Fournisseur : {settings.llm_provider} · {model or 'non configuré'}")
    st.divider()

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
        render_quiz_generator(settings, doc_repo, quiz_repo)
    elif current_page == "Passer un quiz":
        render_quiz_runner(doc_repo, quiz_repo, attempt_repo)
    elif current_page == "Fiches de révision":
        render_flashcards_view(doc_repo, quiz_repo)
    elif current_page == "Carnet d’erreurs":
        render_mistakes_view(NotebookRepository(db))
    elif current_page == "Rendez-vous":
        render_revision_session(doc_repo, quiz_repo, analytics_service)
    elif current_page == "Planning":
        render_planning_view(doc_repo, quiz_repo, analytics_service)
    elif current_page == "Fil des connaissances":
        render_knowledge_map(doc_repo, analytics_service)
    elif current_page == "Suivi & ML":
        render_analytics_view(
            settings, doc_repo, quiz_repo, attempt_repo, analytics_service, recommender
        )
    elif current_page == "Paramètres":
        render_settings_view(settings)


if __name__ == "__main__":
    main()
