"""Examen d'entraînement à partir des questions déjà enregistrées."""
import math
import random
import time

import streamlit as st

from app.course_labels import document_labels
from src.repository.document_repository import DocumentRepository
from src.repository.quiz_repository import QuizRepository


def _question_bank(repo, doc_id):
    groups = {False: {}, True: {}}
    for quiz in repo.list_quizzes_for_document(doc_id):
        bank = groups[quiz.model_name.startswith("mock")]
        for question in repo.get_quiz_questions(quiz.id):
            bank.setdefault(question.statement.strip().casefold(), question)
    return list(groups[False].values()), list(groups[True].values())


def render_exam_view(doc_repo: DocumentRepository, quiz_repo: QuizRepository):
    st.caption("Un examen blanc sans correction immédiate, à partir des quiz enregistrés.")
    session = st.session_state.get("exam_session")
    if session is None:
        labels = document_labels(doc_repo)
        if not labels:
            st.info("Importez un cours et générez des quiz pour constituer une banque de questions.")
            return
        doc_id = st.selectbox("Cours", list(labels), format_func=labels.get, key="exam_doc")
        real, demo = _question_bank(quiz_repo, doc_id)
        bank = real or demo
        if len(bank) < 2:
            st.info("Générez au moins deux questions différentes dans ce cours.")
            return
        if not real:
            st.warning("Examen de démonstration : les questions disponibles sont fictives.")
        st.caption(f"{len(bank)} questions disponibles. La diversité des chapitres dépend de vos quiz.")
        count = st.selectbox("Nombre de questions", list(range(2, min(20, len(bank)) + 1)), index=min(8, len(bank) - 2))
        minutes = st.selectbox("Durée", [5, 10, 15, 20, 30], index=1, format_func=lambda n: f"{n} min")
        if st.button("Commencer l’examen", type="primary"):
            for key in list(st.session_state):
                if key.startswith("exam_choice_"):
                    del st.session_state[key]
            st.session_state["exam_session"] = {
                "questions": random.sample(bank, count), "answers": {}, "position": 0,
                "deadline": time.monotonic() + minutes * 60, "finished": False,
                "demo": not real,
            }
            st.rerun()
        return

    questions = session["questions"]
    if time.monotonic() >= session["deadline"]:
        session["finished"] = True
    if session["finished"]:
        correct = sum(session["answers"].get(q.id) == q.correct_answer for q in questions)
        st.metric("Score", f"{100 * correct / len(questions):.0f} %")
        st.caption(f"{correct}/{len(questions)} bonnes réponses · les questions sans réponse comptent comme incorrectes.")
        if session["demo"]:
            st.warning("Ce résultat de démonstration ne mesure pas vos connaissances.")
        st.caption("Exercice temporaire : ce résultat n'est pas ajouté aux statistiques des quiz.")
        for question in questions:
            with st.expander(question.statement):
                st.write("Votre réponse :", session["answers"].get(question.id, "Sans réponse"))
                st.write("Réponse attendue :", question.correct_answer)
                st.write(question.explanation)
        if st.button("Nouvel examen"):
            del st.session_state["exam_session"]
            st.rerun()
        return

    @st.fragment(run_every=1)
    def timer():
        remaining = max(0, math.ceil(session["deadline"] - time.monotonic()))
        st.caption(f"Temps restant : {remaining // 60:02d}:{remaining % 60:02d}")
        if remaining == 0:
            st.rerun()

    timer()
    position = session["position"]
    question = questions[position]
    st.progress(len(session["answers"]) / len(questions), text=f"Question {position + 1}/{len(questions)}")
    st.subheader(question.statement)
    saved = session["answers"].get(question.id)
    answer = st.radio("Votre réponse", question.choices,
                      index=question.choices.index(saved) if saved in question.choices else None,
                      key=f"exam_choice_{question.id}")
    if answer is not None and time.monotonic() < session["deadline"]:
        session["answers"][question.id] = answer
    previous, following = st.columns(2)
    if previous.button("Précédente", disabled=position == 0):
        session["position"] -= 1
        st.rerun()
    if following.button("Suivante", disabled=position == len(questions) - 1):
        session["position"] += 1
        st.rerun()
    if st.button("Terminer l’examen", type="primary"):
        session["finished"] = True
        st.rerun()
