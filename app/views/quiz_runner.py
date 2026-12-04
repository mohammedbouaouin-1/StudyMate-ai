"""Passer un quiz, conserver les réponses et afficher la correction."""
import time

import streamlit as st

from app.navigation import go_to
from app.course_labels import document_labels
from src.repository.attempt_repository import AttemptRepository
from src.repository.document_repository import DocumentRepository
from src.repository.quiz_repository import QuizRepository
from src.services.quiz_service import AttemptCorrectionResult, QuizService


def render_quiz_runner(
    doc_repo: DocumentRepository,
    quiz_repo: QuizRepository,
    attempt_repo: AttemptRepository,
) -> None:
    doc_map = document_labels(doc_repo)
    if not doc_map:
        st.info("Importez un cours et générez un quiz avant de commencer.")
        return

    retry = st.session_state.pop("retry_quiz", None)
    if retry and retry["doc_id"] in doc_map:
        st.session_state["active_doc_id"] = retry["doc_id"]
        st.session_state["active_quiz_id"] = retry["quiz_id"]
        st.session_state["runner_doc_select"] = retry["doc_id"]
        st.session_state.pop(f"quiz_session_{retry['quiz_id']}", None)
        st.session_state.pop("runner_quiz_select", None)

    doc_ids = list(doc_map.keys())
    active_doc_id = st.session_state.get("active_doc_id")
    default_doc_idx = doc_ids.index(active_doc_id) if active_doc_id in doc_ids else 0

    col_doc, col_quiz = st.columns([2, 3])
    with col_doc:
        selected_doc_id = st.selectbox(
            "Cours",
            options=doc_ids,
            index=default_doc_idx,
            format_func=lambda doc_id: doc_map[doc_id],
            key="runner_doc_select",
        )

    quizzes = quiz_repo.list_quizzes_for_document(selected_doc_id)
    if not quizzes:
        st.info("Aucun quiz généré pour ce cours.")
        return

    quiz_map = {
        q.id: (
            f"Quiz #{q.id} — {str(q.parameters.get('question_type', 'qcm')).upper()} "
            f"({q.parameters.get('difficulty', 'moyen')}, {q.model_name})"
        )
        for q in quizzes
    }
    quiz_ids = list(quiz_map.keys())
    active_id = st.session_state.get("active_quiz_id")
    default_idx = quiz_ids.index(active_id) if active_id in quiz_ids else 0

    with col_quiz:
        selected_quiz_id = st.selectbox(
            "Quiz à passer",
            options=quiz_ids,
            index=default_idx,
            format_func=lambda qid: quiz_map[qid],
            key="runner_quiz_select",
        )

    selected_quiz = next(quiz for quiz in quizzes if quiz.id == selected_quiz_id)
    if selected_quiz.model_name.startswith("mock"):
        st.caption("Quiz de démonstration : les questions sont fictives. Le score ne mesure pas votre connaissance du cours.")

    questions = quiz_repo.get_quiz_questions(selected_quiz_id)
    if not questions:
        st.warning("Ce quiz ne contient aucune question.")
        return

    # Une session par quiz conserve les réponses même lors des reruns Streamlit.
    session_key = f"quiz_session_{selected_quiz_id}"
    session = st.session_state.setdefault(session_key, {
        "position": 0, "answers": {}, "started": time.monotonic(), "correction": None,
    })
    correction = session["correction"]
    if correction is not None:
        _render_correction(correction)
        if correction.correct_answers < correction.total_questions:
            if st.button("Retrouver mes erreurs dans le carnet"):
                go_to("Carnet d’erreurs")
        if st.button("Refaire ce quiz", key=f"retake_{selected_quiz_id}"):
            del st.session_state[session_key]
            st.rerun()
        return

    position = min(session["position"], len(questions) - 1)
    question = questions[position]
    answers = session["answers"]
    total = len(questions)
    progress = st.empty()
    with st.container(border=True):
        st.caption(f"Question {position + 1} / {total} · {question.topic_name} · {question.difficulty}")
        st.subheader(question.statement)
        saved_answer = answers.get(question.id)
        widget_key = f"quiz_choice_{selected_quiz_id}_{question.id}"
        choice = st.radio(
            "Votre réponse",
            options=question.choices,
            index=question.choices.index(saved_answer) if saved_answer in question.choices else None,
            key=widget_key,
        )
        if choice is not None:
            answers[question.id] = choice
    progress.progress(len(answers) / total, text=f"{len(answers)} réponse(s) sur {total}")

    previous, following = st.columns(2)
    if previous.button("Précédente", disabled=position == 0, use_container_width=True):
        session["position"] -= 1
        st.rerun()
    if following.button(
        "Suivante", type="primary", disabled=position == total - 1 or choice is None,
        use_container_width=True,
    ):
        session["position"] += 1
        st.rerun()

    # Accès direct : l'étudiant peut relire et modifier une réponse.
    target = st.selectbox(
        "Aller à une question", list(range(total)), index=position,
        format_func=lambda i: f"Question {i + 1}" + (" · répondue" if questions[i].id in answers else ""),
        key=f"quiz_jump_{selected_quiz_id}_{position}",
    )
    if target != position:
        session["position"] = target
        st.rerun()

    if st.button("Terminer et corriger", type="primary", disabled=len(answers) != total):
        try:
            service = QuizService(None, doc_repo, quiz_repo, attempt_repo)
            session["correction"] = service.submit_attempt(
                quiz_id=selected_quiz_id,
                answers_by_question_id=answers,
                duration_seconds=time.monotonic() - session["started"],
            )
            st.rerun()
        except ValueError as exc:
            st.error(str(exc))


def _render_correction(result: AttemptCorrectionResult) -> None:
    st.subheader(f"Correction · Tentative #{result.attempt_id}")
    a, b, c = st.columns(3)
    a.metric("Score", f"{result.score:.1f} %")
    b.metric("Bonnes réponses", f"{result.correct_answers}/{result.total_questions}")
    c.metric("Durée", f"{result.duration_seconds:.0f} s" if result.duration_seconds else "—")
    if result.score >= 80:
        st.success("Vous avez retrouvé l'essentiel.")
    elif result.score >= 50:
        st.info("Reprenez les questions qui vous ont fait hésiter.")
    else:
        st.warning("Ce chapitre mérite encore un peu de travail.")

    for idx, item in enumerate(result.details, start=1):
        with st.container(border=True):
            st.text(f"Q{idx}. {item.statement}")
            st.caption(f"Notion : {item.topic_name}")
            if item.is_correct:
                st.success(f"Correct : {item.student_answer}")
            else:
                st.error(f"Votre réponse : {item.student_answer}")
                st.success(f"Réponse attendue : {item.correct_answer}")
            st.write(item.explanation)
            if item.source_excerpt:
                with st.expander("Extrait du cours"):
                    st.text(item.source_excerpt)
