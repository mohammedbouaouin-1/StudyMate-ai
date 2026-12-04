import html
import time

import streamlit as st

from app.course_labels import document_labels
from app.styles import render_html
from src.config import Settings
from src.repository.attempt_repository import AttemptRepository
from src.repository.document_repository import DocumentRepository
from src.repository.quiz_repository import QuizRepository
from src.services.llm_service import LLMError, create_llm_provider
from src.services.quiz_service import QuizService
from app.views.quiz_runner import render_quiz_runner  # Compatibilité avec les anciens imports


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

    doc_map = document_labels(doc_repo)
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

