import html
import time

import streamlit as st

from app.styles import render_html
from src.config import Settings
from src.repository.attempt_repository import AttemptRepository
from src.repository.document_repository import DocumentRepository
from src.repository.quiz_repository import QuizRepository
from src.services.llm_service import LLMError, create_llm_provider
from src.services.quiz_service import AttemptCorrectionResult, QuizService


def _document_labels(doc_repo: DocumentRepository) -> dict[int, str]:
    documents = doc_repo.list_documents()
    counts: dict[str, int] = {}
    for doc in documents:
        counts[doc.name] = counts.get(doc.name, 0) + 1
    return {
        doc.id: f"#{doc.id} — {doc.name}" if counts[doc.name] > 1 else doc.name
        for doc in documents
        if doc.id is not None
    }


def render_quiz_generator(
    settings: Settings,
    doc_repo: DocumentRepository,
    quiz_repo: QuizRepository,
    attempt_repo: AttemptRepository,
) -> None:
    if settings.llm_provider.strip().lower() == "mock":
        st.warning(
            "Mode démonstration (`mock`) actif : les questions générées sont factices. "
            "Configurez `LLM_PROVIDER=gemini` et `GEMINI_API_KEY` dans `.env` "
            "pour générer de vraies questions à partir de vos cours."
        )

    doc_map = _document_labels(doc_repo)
    if not doc_map:
        st.info("Importez d'abord un cours dans « Mes cours ».")
        return

    target = st.session_state.pop("quiz_target", None)
    if target and target["doc_id"] in doc_map:
        st.session_state["quiz_gen_doc_select"] = target["doc_id"]
        st.session_state["quiz_focus_query"] = target["topic"]
        st.session_state["quiz_gen_section"] = None
        st.session_state["quiz_gen_difficulty"] = target.get("difficulty", "moyen")

    with st.container(border=True):
        st.subheader("Que voulez-vous travailler sans vos notes ?")
        selected_doc_id = st.selectbox(
            "Cours cible",
            options=list(doc_map.keys()),
            format_func=lambda doc_id: doc_map[doc_id],
            key="quiz_gen_doc_select",
        )

        sections = doc_repo.get_sections(selected_doc_id)
        section_options: list[int | None] = [None] + [
            sec.id for sec in sections if sec.id is not None
        ]
        section_labels: dict[int | None, str] = {None: "Tout le document"} | {
            sec.id: f"{sec.order_index}. {sec.title}"
            for sec in sections
            if sec.id is not None
        }

        col1, col2, col3, col4 = st.columns(4)
        with col1:
            selected_section_id = st.selectbox(
                "Chapitre / Section",
                options=section_options,
                format_func=lambda sec_id: section_labels[sec_id],
                key="quiz_gen_section",
            )
        with col2:
            question_type = st.selectbox(
                "Type de questions",
                options=["qcm", "vrai_faux"],
                format_func=lambda t: "QCM (4 choix)" if t == "qcm" else "Vrai / Faux",
            )
        with col3:
            difficulty = st.selectbox(
                "Niveau", options=["facile", "moyen", "difficile"], index=1, key="quiz_gen_difficulty"
            )
        with col4:
            num_questions = st.slider("Questions", min_value=2, max_value=10, value=5)

        focus_query = st.text_input(
            "Notion à travailler (facultatif)",
            placeholder="Le point du cours qui vous échappe…",
            disabled=selected_section_id is not None,
            key="quiz_focus_query",
        )
        if st.button("Générer le quiz", type="primary"):
            try:
                provider = create_llm_provider(settings)
                quiz_service = QuizService(provider, doc_repo, quiz_repo, attempt_repo)
                with st.spinner(f"Génération en cours via {provider.model_name}..."):
                    result = quiz_service.generate_and_save_quiz(
                        document_id=selected_doc_id,
                        section_id=selected_section_id,
                        num_questions=num_questions,
                        difficulty=difficulty,
                        question_type=question_type,
                        focus_query=focus_query if selected_section_id is None else None,
                    )
                st.session_state["active_doc_id"] = selected_doc_id
                st.session_state["active_quiz_id"] = result.quiz_id
                st.session_state["quiz_start_time"] = time.monotonic()
                st.session_state["last_generated_quiz_id"] = result.quiz_id
                st.session_state.pop("last_correction", None)
                if len(result.questions) < num_questions:
                    st.warning(f"{len(result.questions)} questions valides sur {num_questions} demandées. Les questions non conformes ont été écartées.")
                st.success(
                    f"Quiz #{result.quiz_id} prêt ({len(result.questions)} question(s), "
                    f"modèle {result.model_name})."
                )
            except (LLMError, ValueError) as exc:
                st.error(str(exc))

    active_qid = st.session_state.get("active_quiz_id")
    if (
        active_qid is not None
        and st.session_state.get("last_generated_quiz_id") == active_qid
        and st.button("Passer ce quiz maintenant", type="primary")
    ):
        st.session_state["current_page"] = "Passer un quiz"
        st.rerun()

    quizzes = quiz_repo.list_quizzes_for_document(selected_doc_id)
    if quizzes:
        st.subheader("Quiz récents pour ce cours")
        for quiz in quizzes[:5]:
            q_type = str(quiz.parameters.get("question_type", "qcm")).upper()
            q_diff = str(quiz.parameters.get("difficulty", "moyen"))
            q_num = quiz.parameters.get("num_questions", "-")
            render_html(
                f"""
                <div class="sm-card">
                    <strong>Quiz #{quiz.id}</strong> — {html.escape(q_type)} ({html.escape(str(q_num))} questions)
                    <div class="sm-meta">
                        Niveau : {html.escape(q_diff)} · Modèle : {html.escape(quiz.model_name)} · Créé le {html.escape(quiz.created_at)}
                    </div>
                </div>
                """
            )


def render_quiz_runner(
    settings: Settings,
    doc_repo: DocumentRepository,
    quiz_repo: QuizRepository,
    attempt_repo: AttemptRepository,
) -> None:
    doc_map = _document_labels(doc_repo)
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

    questions = quiz_repo.get_quiz_questions(selected_quiz_id)
    if not questions:
        st.warning("Ce quiz ne contient aucune question.")
        return

    # Une session par quiz conserve les réponses même lors des reruns Streamlit.
    session_key = f"quiz_session_{selected_quiz_id}"
    session = st.session_state.setdefault(session_key, {
        "position": 0, "answers": {}, "started": time.monotonic(), "correction": None,
    })
    if session["correction"] is not None:
        _render_correction(session["correction"])
        if session["correction"].correct_answers < session["correction"].total_questions:
            if st.button("Retrouver mes erreurs dans le carnet"):
                st.session_state["current_page"] = "Carnet d’erreurs"
                st.rerun()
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
        st.text(question.statement)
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
    if result.score >= 80:
        banner_class = "sm-score-high"
        summary_msg = "Vous avez retrouvé l’essentiel sans le cours. Relisez les réponses qui vous ont fait hésiter."
    elif result.score >= 50:
        banner_class = "sm-score-mid"
        summary_msg = "Une partie du cours est bien retenue. Les erreurs indiquent où reprendre."
    else:
        banner_class = "sm-score-low"
        summary_msg = "Ce chapitre demande encore un peu de travail. Reprenez les explications une par une."

    duration_label = f"{result.duration_seconds:.0f} s" if result.duration_seconds else "—"
    render_html(
        f"""
        <div class="sm-score-box {banner_class}">
            <div>
                <div class="sm-serif" style="font-size:1.25rem; font-weight:600;">
                    Correction · Tentative #{result.attempt_id} — {result.score:.1f} %
                </div>
                <div style="font-size:0.9rem; margin-top:0.2rem;">{summary_msg}</div>
            </div>
            <div style="font-size:0.9rem; font-weight:600;">
                {result.correct_answers} / {result.total_questions} justes · {duration_label}
            </div>
        </div>
        """
    )

    for idx, item in enumerate(result.details, start=1):
        card_class = "sm-card-ok" if item.is_correct else "sm-card-ko"
        pill = (
            '<span class="sm-pill sm-pill-sage">Correct</span>'
            if item.is_correct
            else '<span class="sm-pill sm-pill-crimson">Incorrect</span>'
        )
        expected_html = (
            ""
            if item.is_correct
            else f"<div><strong>Réponse attendue :</strong> {html.escape(item.correct_answer)}</div>"
        )
        excerpt_html = (
            f'<div class="sm-excerpt">Extrait du cours : « {html.escape(item.source_excerpt)} »</div>'
            if item.source_excerpt
            else ""
        )

        render_html(
            f"""
            <div class="sm-card {card_class}">
                <div style="display:flex; justify-content:space-between; align-items:flex-start; gap:0.75rem;">
                    <strong>Q{idx}. {html.escape(item.statement)}</strong>
                    {pill}
                </div>
                <div class="sm-meta" style="margin-bottom:0.45rem;">Notion : {html.escape(item.topic_name)}</div>
                <div><strong>Votre réponse :</strong> {html.escape(item.student_answer)}</div>
                {expected_html}
                <div style="margin-top:0.45rem; color:#3D3832;">{html.escape(item.explanation)}</div>
                {excerpt_html}
            </div>
            """
        )
