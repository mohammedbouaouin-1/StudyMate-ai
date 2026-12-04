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
    "Passer un quiz", "Fiches de révision", "Planning", "Suivi & ML",
])
def test_page_renders(app, page):
    app.session_state["current_page"] = page
    app.run()
    assert not app.exception
