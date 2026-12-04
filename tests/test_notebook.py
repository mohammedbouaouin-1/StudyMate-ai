from src.repository.attempt_repository import AttemptRepository
from src.repository.database import Database
from src.repository.notebook_repository import NotebookRepository


def setup_notebook(tmp_path):
    db = Database(tmp_path / "notes.db")
    db.initialize()
    with db.connect() as conn:
        doc = conn.execute("INSERT INTO documents(name, local_path) VALUES ('Cours', 'cours.txt')").lastrowid
        section = conn.execute(
            "INSERT INTO sections(document_id, title, content, order_index) VALUES (?, 'Chapitre', 'Texte', 1)", (doc,)
        ).lastrowid
        quiz = conn.execute("INSERT INTO quizzes(document_id, parameters_json) VALUES (?, '{}')", (doc,)).lastrowid
        question = conn.execute(
            """INSERT INTO questions(quiz_id, statement, choices_json, correct_answer, explanation)
               VALUES (?, 'Question ?', '["A","B"]', 'A', 'Explication')""", (quiz,)
        ).lastrowid
    return db, doc, section, quiz, question


def test_mistake_tracks_latest_answer(tmp_path):
    db, doc, _, quiz, question = setup_notebook(tmp_path)
    attempts = AttemptRepository(db)
    notebook = NotebookRepository(db)
    assert notebook.list_mistakes() == []
    attempts.save_attempt(quiz, 0, 2, [(question, "B", False)])
    mistake = notebook.list_mistakes(doc)[0]
    assert mistake.error_count == 1
    assert mistake.student_answer == "B"
    assert not mistake.resolved
    attempts.save_attempt(quiz, 100, 2, [(question, "A", True)])
    assert notebook.list_mistakes()[0].resolved
    attempts.save_attempt(quiz, 0, 2, [(question, "B", False)])
    mistake = notebook.list_mistakes()[0]
    assert mistake.error_count == 2
    assert not mistake.resolved
    assert notebook.list_mistakes(999) == []


def test_notes_are_persistent_and_can_be_removed(tmp_path):
    db, _, section, _, _ = setup_notebook(tmp_path)
    notebook = NotebookRepository(db)
    assert notebook.get_note(section) == ""
    notebook.save_note(section, "  Mon exemple  ")
    assert NotebookRepository(db).get_note(section) == "Mon exemple"
    notebook.save_note(section, "Une nouvelle note")
    assert notebook.get_note(section) == "Une nouvelle note"
    notebook.save_note(section, "  ")
    assert notebook.get_note(section) == ""


def test_deleting_course_removes_notes_and_mistakes(tmp_path):
    db, doc, section, quiz, question = setup_notebook(tmp_path)
    notebook = NotebookRepository(db)
    notebook.save_note(section, "Mon exemple")
    AttemptRepository(db).save_attempt(quiz, 0, 2, [(question, "B", False)])
    with db.connect() as conn:
        conn.execute("DELETE FROM documents WHERE id = ?", (doc,))
    assert notebook.get_note(section) == ""
    assert notebook.list_mistakes() == []
