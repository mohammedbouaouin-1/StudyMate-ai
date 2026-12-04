from datetime import UTC, datetime

import pandas as pd
import streamlit as st

from app.navigation import go_to
from app.course_labels import document_labels
from app.views.ml_lab import render_ml_lab
from src.config import Settings
from src.models.schemas import TopicStatsSchema
from src.ml.model import MasteryPredictor
from src.ml.simulator import generate_training_dataset
from src.repository.attempt_repository import AttemptRepository
from src.repository.document_repository import DocumentRepository
from src.repository.quiz_repository import QuizRepository
from src.services.analytics_service import AnalyticsService
from src.services.llm_service import LLMError, create_llm_provider
from src.services.quiz_service import QuizService
from src.services.recommendation_service import RecommendationService
from src.services.spaced_repetition import SpacedRepetitionService


@st.cache_resource
def _get_trained_predictor() -> MasteryPredictor:
    dataset = generate_training_dataset(n_students=40, n_topics=6, n_sessions=20, seed=42)
    predictor = MasteryPredictor(random_state=42)
    predictor.evaluate_models(dataset)
    return predictor


def render_analytics_view(
    settings: Settings,
    doc_repo: DocumentRepository,
    quiz_repo: QuizRepository,
    attempt_repo: AttemptRepository,
    analytics_service: AnalyticsService,
    recommender: RecommendationService,
) -> None:
    labels = document_labels(doc_repo)
    if not labels:
        st.info("Importez un cours et réalisez un quiz pour visualiser vos statistiques.")
        return

    doc_options = [None, *labels]
    doc_labels = {None: "Tous les cours", **labels}
    selected_doc_id = st.selectbox(
        "Périmètre d'analyse",
        options=doc_options,
        index=0,
        format_func=lambda doc_id: doc_labels[doc_id],
        key="analytics_doc_select",
    )

    overview = analytics_service.get_overview(document_id=selected_doc_id)
    a, b, c, d = st.columns(4)
    a.metric("Tentatives", overview.attempts_count)
    b.metric("Score moyen", f"{overview.average_score:.1f} %" if overview.attempts_count else "—")
    c.metric("Meilleur score", f"{overview.best_score:.1f} %" if overview.attempts_count else "—")
    d.metric("À revoir", overview.to_review_count)
    st.caption(f"{overview.total_answers} réponses · {overview.mastered_count} notions plutôt maîtrisées · {overview.in_progress_count} en cours")

    detail = st.radio("Afficher", ["Résultats", "Recommandations", "Laboratoire ML"], horizontal=True)
    if detail == "Laboratoire ML":
        render_ml_lab()
        return
    if detail == "Résultats":
        _render_charts(
            analytics_service.get_score_history_df(document_id=selected_doc_id),
            analytics_service.get_topic_stats_df(document_id=selected_doc_id),
        )
        return

    topic_stats = analytics_service.get_topic_stats(document_id=selected_doc_id)
    section_by_topic: dict[int, int | None] = {}
    if selected_doc_id is not None:
        for topic in doc_repo.get_topics(selected_doc_id):
            if topic.id is not None:
                section_by_topic[topic.id] = topic.section_id

    recommendations = recommender.recommend_next_revisions(
        topic_stats=topic_stats,
        section_id_by_topic=section_by_topic,
        top_k=3,
    )

    st.subheader("Prochaines révisions recommandées")
    if not recommendations:
        st.info("Aucune notion disponible pour établir une recommandation.")
    else:
        for idx, rec in enumerate(recommendations, start=1):
            if rec.status == "non_evaluee":
                status = "À découvrir"
            elif rec.priority_score >= 0.6:
                status = "Prioritaire"
            elif rec.priority_score >= 0.35:
                status = "À consolider"
            else:
                status = "Acquis"
            col_info, col_action = st.columns([3, 1], vertical_alignment="center")
            with col_info:
                st.text(f"{idx}. {rec.topic_name}")
                st.caption(f"{status} · Niveau : {rec.suggested_difficulty} · Priorité : {rec.priority_score:.2f}")
                st.write(rec.reason)
            with col_action:
                if selected_doc_id is not None and st.button(
                    "Réviser",
                    key=f"revise_rec_{rec.topic_id}",
                    type="primary",
                    use_container_width=True,
                ):
                    try:
                        provider = create_llm_provider(settings)
                        quiz_service = QuizService(provider, doc_repo, quiz_repo, attempt_repo)
                        with st.spinner("Génération du quiz ciblé..."):
                            res = quiz_service.generate_and_save_quiz(
                                document_id=selected_doc_id,
                                section_id=rec.section_id,
                                num_questions=5,
                                difficulty=rec.suggested_difficulty,
                                question_type="qcm",
                                focus_query=rec.topic_name if rec.section_id is None else None,
                            )
                        st.session_state["active_doc_id"] = selected_doc_id
                        st.session_state["active_quiz_id"] = res.quiz_id
                        go_to("Passer un quiz")
                    except (LLMError, ValueError) as exc:
                        st.error(str(exc))

    if topic_stats:
        _render_schedule(topic_stats)


def _render_charts(history_df: pd.DataFrame, topics_df: pd.DataFrame) -> None:
    col_left, col_right = st.columns(2, gap="large")
    with col_left:
        st.subheader("Évolution des scores")
        if history_df.empty:
            st.info("Aucune tentative enregistrée.")
        else:
            st.line_chart(history_df, x="started_at", y="score")

    with col_right:
        st.subheader("Maîtrise par notion")
        evaluated_df = topics_df[topics_df["Réponses"] > 0] if not topics_df.empty else topics_df
        if evaluated_df.empty:
            st.info("Répondez à au moins un quiz pour afficher les performances par notion.")
        else:
            st.bar_chart(evaluated_df, x="Notion", y="Taux de réussite (%)", horizontal=True)
            st.caption("Les statuts détaillés sont indiqués dans le tableau.")

    if not topics_df.empty:
        col_title, col_export = st.columns([3, 1], vertical_alignment="center")
        with col_title:
            st.subheader("Détail par notion")
        with col_export:
            csv_bytes = topics_df.drop(columns=["topic_id"]).to_csv(index=False).encode("utf-8")
            st.download_button(
                label="Exporter CSV",
                data=csv_bytes,
                file_name="studymate_notions.csv",
                mime="text/csv",
                use_container_width=True,
            )
        st.dataframe(
            topics_df.drop(columns=["topic_id"]),
            use_container_width=True,
            hide_index=True,
        )


def _render_schedule(topic_stats: list[TopicStatsSchema]) -> None:
    st.divider()
    st.subheader("Les prochaines révisions")
    st.caption(
        "Les dates sont des repères heuristiques fondés sur les résultats de quiz, pas des dates optimales garanties."
    )
    now = datetime.now(UTC)
    sr_service = SpacedRepetitionService()
    schedule = sr_service.build_schedule(topic_stats, now=now)
    stats_by_id = {s.topic_id: s for s in topic_stats}
    show_prediction = st.checkbox("Afficher les estimations ML expérimentales", value=False)
    if show_prediction:
        st.warning("Modèle entraîné sur des profils simulés. Ces estimations ne sont pas des probabilités validées sur de vrais étudiants.")
    live_predictor = _get_trained_predictor() if show_prediction else None

    schedule_rows = []
    for item in schedule:
        stat = stats_by_id[item.topic_id]
        days_since = 7.0
        if stat.last_activity is not None:
            last = stat.last_activity
            if last.tzinfo is None:
                last = last.replace(tzinfo=UTC)
            days_since = max(0.0, (now - last).total_seconds() / 86400.0)
        prev_rate = stat.success_rate if stat.attempts_count > 0 else 0.5
        row = {
            "Notion": item.topic_name,
            "Échéance": item.due_label,
            "Intervalle (heuristique)": f"{item.interval_days} j" if item.interval_days else "—",
            "Facteur facilité": item.ease_factor,
        }
        if live_predictor is not None:
            probability = live_predictor.predict_success_probability(
                attempts_count=stat.attempts_count,
                prev_success_rate=prev_rate,
                days_since_last=days_since,
                difficulty_code=1,
            )
            row["Estimation simulée (niveau moyen)"] = f"{probability * 100:.0f} %"
        schedule_rows.append(row)
    st.dataframe(
        pd.DataFrame(schedule_rows),
        use_container_width=True,
        hide_index=True,
    )
