import os
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from src.repository.database import Database


APP = Path(__file__).resolve().parents[1] / "app" / "main.py"


@pytest.fixture
def app(tmp_path, monkeypatch):
    db_path = tmp_path / "test.db"
    monkeypatch.setenv("DATABASE_PATH", str(db_path))
    monkeypatch.setenv("UPLOAD_DIR", str(tmp_path / "uploads"))
    monkeypatch.setenv("LLM_PROVIDER", "mock")
    db = Database(db_path)
    db.initialize()
    with db.connect() as conn:
        doc_id = conn.execute("INSERT INTO documents(name, local_path) VALUES ('Python', 'test.txt')").lastrowid
        conn.execute(
            "INSERT INTO sections(document_id, title, content, order_index) VALUES (?, 'Listes', 'Les listes Python sont modifiables.', 1)",
            (doc_id,),
        )
        quiz_id = conn.execute(
            "INSERT INTO quizzes(document_id, parameters_json) VALUES (?, '{}')", (doc_id,)
        ).lastrowid
        conn.execute(
            """INSERT INTO questions(quiz_id, statement, choices_json, correct_answer, explanation)
               VALUES (?, 'Les listes sont modifiables ?', '["Vrai","Faux"]', 'Vrai', 'Explication')""",
            (quiz_id,),
        )
    return AppTest.from_file(str(APP), default_timeout=30)


@pytest.mark.parametrize("page", [
    "Accueil", "Mes cours", "Tuteur IA", "Générer un quiz",
    "Passer un quiz", "Fiches de révision", "Planning", "Suivi & ML", "Paramètres", "Carnet d’erreurs", "Rendez-vous", "Fil des connaissances", "Examen blanc", "Réponse libre", "Bilan hebdomadaire",
])
def test_page_renders(app, page):
    app.session_state["current_page"] = page
    app.run()
    assert not app.exception


def test_quiz_answer_and_correction(app):
    app.session_state["current_page"] = "Passer un quiz"
    app.run()
    assert not app.exception
    app.radio[0].set_value("Vrai").run()
    button = next(button for button in app.button if button.label == "Terminer et corriger")
    assert not button.disabled
    button.click().run()
    assert not app.exception
    assert any(button.label == "Refaire ce quiz" for button in app.button)


def test_flashcard_rating(app):
    app.session_state["current_page"] = "Fiches de révision"
    app.run()
    next(button for button in app.button if button.label == "Révéler").click().run()
    assert not app.exception
    next(button for button in app.button if button.label == "Bien retenue").click().run()
    assert not app.exception
    assert any("Toutes les fiches sont à jour" in message.value for message in app.success)


def test_mistake_notebook_retry(app):
    app.session_state["current_page"] = "Passer un quiz"
    app.run()
    app.radio[0].set_value("Faux").run()
    next(button for button in app.button if button.label == "Terminer et corriger").click().run()
    next(button for button in app.button if button.label == "Retrouver mes erreurs dans le carnet").click().run()
    assert not app.exception
    next(button for button in app.button if button.label == "Retenter le quiz").click().run()
    assert not app.exception
    assert any(button.label == "Terminer et corriger" for button in app.button)
    app.radio[0].set_value("Vrai").run()
    next(button for button in app.button if button.label == "Terminer et corriger").click().run()
    assert not app.exception
    next(button for button in app.button if button.label == "Réviser").click().run()
    next(button for button in app.button if button.label == "Carnet d’erreurs").click().run()
    assert not app.exception
    assert any(metric.label == "Retrouvées depuis" and metric.value == "1" for metric in app.metric)


def test_short_revision_session(app):
    app.session_state["current_page"] = "Rendez-vous"
    app.run()
    next(button for button in app.button if button.label == "Préparer mon rendez-vous").click().run()
    assert not app.exception
    next(button for button in app.button if button.label == "Retourner la fiche").click().run()
    next(button for button in app.button if button.label == "Bien retenue").click().run()
    assert not app.exception
    assert any(button.label == "Un autre rendez-vous" for button in app.button)


def test_knowledge_map_opens_targeted_quiz(app):
    db = Database(Path(os.environ["DATABASE_PATH"]))
    with db.connect() as conn:
        conn.execute("INSERT INTO topics(document_id, section_id, name) VALUES (1, 1, 'Listes')")
    app.session_state["current_page"] = "Fil des connaissances"
    app.run()
    assert not app.exception
    next(button for button in app.button if button.label == "Travailler cette notion").click().run()
    assert not app.exception
    assert app.session_state["current_page"] == "Générer un quiz"


def test_sample_import_and_duplicate(app):
    from src.repository.document_repository import DocumentRepository

    repository = DocumentRepository(Database(Path(os.environ["DATABASE_PATH"])))
    initial_count = len(repository.list_documents())
    app.session_state["current_page"] = "Mes cours"
    app.run()
    next(button for button in app.button if button.label == "Charger le cours d'exemple").click().run()
    assert not app.exception
    assert len(repository.list_documents()) == initial_count + 1
    next(button for button in app.button if button.label == "Charger le cours d'exemple").click().run()
    assert not app.exception
    assert len(repository.list_documents()) == initial_count + 1


def test_annotation_and_summary(app):
    from src.repository.notebook_repository import NotebookRepository

    app.session_state["current_page"] = "Mes cours"
    app.run()
    next(area for area in app.text_area if area.label == "Ma note personnelle").set_value("Mon exemple de liste.")
    next(button for button in app.button if button.label == "Garder dans mes marges").click().run()
    assert not app.exception
    notebook = NotebookRepository(Database(Path(os.environ["DATABASE_PATH"])))
    assert notebook.get_note(1) == "Mon exemple de liste."
    next(button for button in app.button if button.label == "Générer la fiche").click().run()
    assert not app.exception
    assert app.session_state["summary_cache_1_None"] is not None


def test_generate_then_open_quiz(app):
    from src.repository.quiz_repository import QuizRepository

    app.session_state["current_page"] = "Générer un quiz"
    app.run()
    next(button for button in app.button if button.label == "Générer le quiz").click().run()
    assert not app.exception
    quiz_id = app.session_state["last_generated_quiz_id"]
    repository = QuizRepository(Database(Path(os.environ["DATABASE_PATH"])))
    assert len(repository.get_quiz_questions(quiz_id)) == 5
    next(button for button in app.button if button.label == "Passer ce quiz maintenant").click().run()
    assert not app.exception
    assert app.session_state["current_page"] == "Passer un quiz"
    assert f"quiz_session_{quiz_id}" in app.session_state


def test_overview_includes_answers_without_topic(app):
    from src.repository.attempt_repository import AttemptRepository
    from src.services.analytics_service import AnalyticsService

    db = Database(Path(os.environ["DATABASE_PATH"]))
    AttemptRepository(db).save_attempt(1, 100, 1, [(1, "Vrai", True)])
    analytics = AnalyticsService(db)
    assert analytics.get_overview().total_answers == 1
    assert analytics.get_overview(document_id=1).total_answers == 1
    assert analytics.get_overview(document_id=999).total_answers == 0


def test_goal_saved_and_daily_plan(app):
    from src.repository.goal_repository import GoalRepository
    db = Database(Path(os.environ["DATABASE_PATH"]))
    with db.connect() as conn:
        conn.execute("INSERT INTO topics(document_id, section_id, name) VALUES (1, 1, 'Listes')")
    app.session_state["current_page"] = "Accueil"
    app.run()
    next(button for button in app.button if button.label == "Enregistrer mon objectif").click().run()
    assert not app.exception
    assert GoalRepository(db).list_goals()[0].daily_minutes == 30
    assert any("Listes" in item.value for item in app.text)


def test_written_practice(app):
    app.session_state["current_page"] = "Réponse libre"
    app.run()
    assert not app.exception
    app.text_area[0].set_value("On peut modifier les listes.").run()
    next(button for button in app.button if button.label == "Comparer ma réponse").click().run()
    assert not app.exception
    assert any("Éléments de correction" in item.value for item in app.subheader)


def test_exam_finishes_when_time_expires(app):
    db = Database(Path(os.environ["DATABASE_PATH"]))
    with db.connect() as conn:
        conn.execute("""INSERT INTO questions(quiz_id, statement, choices_json, correct_answer, explanation)
                        VALUES (1, 'Une liste est immuable ?', '["Vrai","Faux"]', 'Faux', 'Une liste est modifiable.')""")
    app.session_state["current_page"] = "Examen blanc"
    app.run()
    next(button for button in app.button if button.label == "Commencer l’examen").click().run()
    assert not app.exception
    assert "exam_session" in app.session_state
    app.session_state["exam_session"]["deadline"] = 0
    app.run()
    assert not app.exception
    assert any(metric.label == "Score" and metric.value == "0 %" for metric in app.metric)


def test_weekly_review(app):
    from src.repository.attempt_repository import AttemptRepository
    db = Database(Path(os.environ["DATABASE_PATH"]))
    AttemptRepository(db).save_attempt(1, 100, 5, [(1, "Vrai", True)])
    app.session_state["current_page"] = "Bilan hebdomadaire"
    app.run()
    assert not app.exception
    assert any(metric.label == "Quiz terminés" and metric.value == "1" for metric in app.metric)
