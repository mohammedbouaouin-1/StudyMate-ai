import html
import time
from datetime import UTC, datetime

import pandas as pd
import plotly.express as px
import streamlit as st

from app.styles import priority_pill_html, render_html, render_stat_strip
from src.config import Settings
from src.ml.model import MasteryPredictor
from src.ml.simulator import compare_revision_strategies, generate_training_dataset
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
    documents = doc_repo.list_documents()

    if not documents:
        st.info("Importez un cours et réalisez un quiz pour visualiser vos statistiques.")
        return

    name_counts: dict[str, int] = {}
    for doc in documents:
        name_counts[doc.name] = name_counts.get(doc.name, 0) + 1

    doc_options: list[int | None] = [None] + [doc.id for doc in documents if doc.id is not None]
    doc_labels: dict[int | None, str] = {None: "Tous les cours"} | {
        doc.id: f"#{doc.id} — {doc.name}" if name_counts[doc.name] > 1 else doc.name
        for doc in documents
        if doc.id is not None
    }
    selected_doc_id = st.selectbox(
        "Périmètre d'analyse",
        options=doc_options,
        index=0,
        format_func=lambda doc_id: doc_labels[doc_id],
        key="analytics_doc_select",
    )

    overview = analytics_service.get_overview(document_id=selected_doc_id)
    render_stat_strip(
        [
            (
                "Tentatives",
                str(overview.attempts_count),
                f"{overview.total_answers} réponse(s) au total",
            ),
            (
                "Score moyen",
                f"{overview.average_score:.1f} %" if overview.attempts_count else "—",
                "Sur le périmètre sélectionné",
            ),
            (
                "Meilleur score",
                f"{overview.best_score:.1f} %" if overview.attempts_count else "—",
                "Record personnel",
            ),
            (
                "À revoir",
                str(overview.to_review_count),
                f"{overview.mastered_count} acquise(s) · {overview.in_progress_count} en cours",
            ),
        ]
    )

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
            pill_html = priority_pill_html(rec.priority_score, rec.status)
            col_info, col_action = st.columns([5, 1])
            with col_info:
                render_html(
                    f"""
                    <div class="sm-card">
                        <div style="display:flex; justify-content:space-between; align-items:center; gap:0.75rem; flex-wrap:wrap;">
                            <strong>{idx}. {html.escape(rec.topic_name)}</strong>
                            <div>
                                {pill_html}
                                <span class="sm-pill sm-pill-stone">Niveau : {html.escape(rec.suggested_difficulty)}</span>
                            </div>
                        </div>
                        <div class="sm-meta">
                            Priorité : {rec.priority_score:.2f} · {html.escape(rec.reason)}
                        </div>
                    </div>
                    """
                )
            with col_action:
                st.write("")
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
                        st.session_state["quiz_start_time"] = time.monotonic()
                        st.session_state.pop("last_correction", None)
                        st.session_state["current_page"] = "Passer un quiz"
                        st.rerun()
                    except (LLMError, ValueError) as exc:
                        st.error(str(exc))

    st.divider()
    history_df = analytics_service.get_score_history_df(document_id=selected_doc_id)
    topics_df = analytics_service.get_topic_stats_df(document_id=selected_doc_id)

    col_left, col_right = st.columns(2, gap="large")
    with col_left:
        st.subheader("Évolution des scores")
        if history_df.empty:
            st.info("Aucune tentative enregistrée.")
        else:
            fig_scores = px.area(
                history_df,
                x="started_at",
                y="score",
                markers=True,
                labels={"started_at": "Date", "score": "Score (%)"},
                range_y=[0, 105],
                color_discrete_sequence=["#3659C9"],
            )
            fig_scores.update_traces(
                fillcolor="rgba(54, 89, 201, 0.12)",
                line={"width": 2.5},
                marker={"size": 7},
            )
            fig_scores.update_layout(
                font={"family": "Segoe UI, sans-serif", "color": "#17243B"},
                plot_bgcolor="rgba(0,0,0,0)",
                paper_bgcolor="rgba(0,0,0,0)",
                yaxis={"gridcolor": "#DCE4F0"},
                xaxis={"showgrid": False},
                margin={"l": 10, "r": 10, "t": 15, "b": 10},
            )
            st.plotly_chart(fig_scores, use_container_width=True)

    with col_right:
        st.subheader("Maîtrise par notion")
        evaluated_df = topics_df[topics_df["Réponses"] > 0] if not topics_df.empty else topics_df
        if evaluated_df.empty:
            st.info("Répondez à au moins un quiz pour afficher les performances par notion.")
        else:
            fig_topics = px.bar(
                evaluated_df,
                x="Taux de réussite (%)",
                y="Notion",
                color="Statut",
                color_discrete_map={
                    "Plutôt maîtrisée": "#2F6F56",
                    "En progression": "#C98A2E",
                    "À revoir": "#3659C9",
                    "Non évaluée": "#9A9288",
                },
                orientation="h",
                range_x=[0, 100],
            )
            fig_topics.update_layout(
                font={"family": "Segoe UI, sans-serif", "color": "#17243B"},
                plot_bgcolor="rgba(0,0,0,0)",
                paper_bgcolor="rgba(0,0,0,0)",
                xaxis={"gridcolor": "#DCE4F0"},
                margin={"l": 10, "r": 10, "t": 15, "b": 10},
                legend_title_text="",
            )
            st.plotly_chart(fig_topics, use_container_width=True)

    if not topics_df.empty:
        col_title, col_export = st.columns([4, 1])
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

    if topic_stats:
        st.divider()
        st.subheader("Planning de révision (Répétition espacée SM-2)")
        st.caption(
            "Calcule la date optimale de révision pour chaque notion et estime la probabilité "
            "de réussite au prochain quiz via Scikit-learn."
        )
        now = datetime.now(UTC)
        sr_service = SpacedRepetitionService()
        schedule = sr_service.build_schedule(topic_stats, now=now)
        stats_by_id = {s.topic_id: s for s in topic_stats}
        st.info("Les probabilités ML sont des estimations issues de données simulées, non validées sur des étudiants réels.")
        live_predictor = _get_trained_predictor()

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
            pred_prob = live_predictor.predict_success_probability(
                attempts_count=stat.attempts_count,
                prev_success_rate=prev_rate,
                days_since_last=days_since,
                difficulty_code=1,
            )
            schedule_rows.append(
                {
                    "Notion": item.topic_name,
                    "Échéance": item.due_label,
                    "Intervalle SM-2": f"{item.interval_days} j" if item.interval_days else "—",
                    "Facteur facilité": item.ease_factor,
                    "Réussite estimée (ML)": f"{pred_prob * 100:.0f} %",
                }
            )
        st.dataframe(
            pd.DataFrame(schedule_rows),
            use_container_width=True,
            hide_index=True,
        )

    st.divider()
    with st.expander("Expérimentation ML (Scikit-learn) — Comparaison des modèles"):
        st.caption(
            "Compare en direct la révision linéaire face au moteur adaptatif, puis évalue "
            "LogisticRegression et RandomForest face à la baseline simple."
        )
        st.caption("Données synthétiques : séparation par étudiant, régression logistique choisie à l’avance. Les scores ne prouvent pas une efficacité réelle.")
        if st.button("Lancer le benchmark ML", key="run_ml_benchmark"):
            with st.spinner("Simulation et entraînement Scikit-learn en cours..."):
                sim_df = compare_revision_strategies(n_students=25, n_topics=6, n_sessions=15)
                dataset = generate_training_dataset(n_students=35, n_topics=6, n_sessions=18)
                predictor = MasteryPredictor(random_state=42)
                benchmarks = predictor.evaluate_models(dataset)
                importance_df = predictor.get_feature_importances()

            b1, b2 = st.columns(2)
            with b1:
                st.markdown("**Révision linéaire vs adaptative (25 profils)**")
                st.metric(
                    "Maîtrise min. moyenne (Linéaire)",
                    f"{sim_df['maitrise_min_lineaire'].mean() * 100:.1f} %",
                )
                st.metric(
                    "Maîtrise min. moyenne (Adaptative)",
                    f"{sim_df['maitrise_min_adaptative'].mean() * 100:.1f} %",
                    delta=f"{(sim_df['maitrise_min_adaptative'].mean() - sim_df['maitrise_min_lineaire'].mean()) * 100:+.1f} %",
                )
            with b2:
                st.markdown("**Benchmark Scikit-learn (Accuracy / F1 / ROC-AUC)**")
                st.dataframe(
                    pd.DataFrame([b.__dict__ for b in benchmarks]),
                    use_container_width=True,
                    hide_index=True,
                )

            if not importance_df.empty:
                st.markdown("**Importance des variables (RandomForest)**")
                fig_imp = px.bar(
                    importance_df,
                    x="Importance",
                    y="Variable",
                    orientation="h",
                    color_discrete_sequence=["#2F6F56"],
                )
                fig_imp.update_layout(
                    font={"family": "Segoe UI, sans-serif", "color": "#17243B"},
                    plot_bgcolor="rgba(0,0,0,0)",
                    paper_bgcolor="rgba(0,0,0,0)",
                    xaxis={"gridcolor": "#DCE4F0"},
                    yaxis={"autorange": "reversed"},
                    height=240,
                    margin={"l": 10, "r": 10, "t": 10, "b": 10},
                )
                st.plotly_chart(fig_imp, use_container_width=True)
