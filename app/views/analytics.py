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
                color_discrete_sequence=["#805236"],
            )
            fig_scores.update_traces(
                fillcolor="rgba(128, 82, 54, 0.12)",
                line={"width": 2.5},
                marker={"size": 7},
            )
            fig_scores.update_layout(
                font={"family": "Segoe UI, sans-serif", "color": "#33251E"},
                plot_bgcolor="rgba(0,0,0,0)",
                paper_bgcolor="rgba(0,0,0,0)",
                yaxis={"gridcolor": "#E0D1BF"},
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
                    "À revoir": "#805236",
                    "Non évaluée": "#9A9288",
                },
                orientation="h",
                range_x=[0, 100],
            )
            fig_topics.update_layout(
                font={"family": "Segoe UI, sans-serif", "color": "#33251E"},
                plot_bgcolor="rgba(0,0,0,0)",
                paper_bgcolor="rgba(0,0,0,0)",
                xaxis={"gridcolor": "#E0D1BF"},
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
            pred_prob = live_predictor.predict_success_probability(
                attempts_count=stat.attempts_count,
                prev_success_rate=prev_rate,
                days_since_last=days_since,
                difficulty_code=1,
            ) if live_predictor is not None else None
            schedule_rows.append(
                {
                    "Notion": item.topic_name,
                    "Échéance": item.due_label,
                    "Intervalle SM-2": f"{item.interval_days} j" if item.interval_days else "—",
                    "Facteur facilité": item.ease_factor,
                    **({"Estimation simulée (niveau moyen)": f"{pred_prob * 100:.0f} %"} if pred_prob is not None else {}),
                }
            )
        st.dataframe(
            pd.DataFrame(schedule_rows),
            use_container_width=True,
            hide_index=True,
        )

    st.divider()
    with st.expander("Le laboratoire du carnet — expériences ML"):
        st.caption("Ce laboratoire utilise uniquement des étudiants fictifs. Il ne mesure pas l'efficacité réelle de StudyMate.")
        students = st.select_slider("Nombre de profils simulés", options=[40, 80, 120], value=40)
        seed = st.number_input("Graine de reproductibilité", min_value=0, max_value=9999, value=42, step=1)
        if st.button("Lancer le benchmark ML", key="run_ml_benchmark"):
            try:
                with st.spinner("Simulation et entraînement Scikit-learn…"):
                    dataset = generate_training_dataset(n_students=students, n_topics=6, n_sessions=20, seed=seed)
                    predictor = MasteryPredictor(random_state=seed)
                    benchmarks = predictor.evaluate_models(dataset)
                    sim_df = compare_revision_strategies(n_students=students, n_topics=6, n_sessions=20, seed=seed)
                st.session_state["ml_experiment"] = (students, seed, predictor, benchmarks, sim_df, len(dataset))
            except ValueError as exc:
                st.session_state.pop("ml_experiment", None)
                st.error(str(exc))

        experiment = st.session_state.get("ml_experiment")
        if experiment is not None:
            used_students, used_seed, predictor, benchmarks, sim_df, rows = experiment
            st.caption(f"Expérience affichée : {used_students} profils, graine {used_seed}, {rows} observations.")
            split = predictor.split_summary
            a, b = st.columns(2)
            a.metric("Étudiants d'entraînement", split["train_students"])
            b.metric("Étudiants de test", split["test_students"])
            st.write("Validation croisée à trois plis par étudiant sur l'entraînement ; test final sur des profils distincts. La régression logistique est choisie à l'avance.")
            table = pd.DataFrame([item.__dict__ for item in benchmarks]).rename(columns={
                "model_name": "Modèle", "accuracy": "Accuracy", "f1": "F1",
                "roc_auc": "AUC test", "brier": "Brier test",
                "cv_auc_mean": "AUC validation", "cv_auc_std": "Écart-type validation",
            })
            st.dataframe(table, hide_index=True, use_container_width=True)
            st.caption("Accuracy : proportion de réponses bien classées. F1 : compromis précision/rappel. AUC : discrimination. Brier : erreur quadratique des probabilités (plus faible = mieux).")

            chosen_model = st.selectbox("Matrice de confusion", list(predictor.confusions))
            matrix = pd.DataFrame(predictor.confusions[chosen_model],
                                  index=["Échec réel", "Réussite réelle"],
                                  columns=["Échec prédit", "Réussite prédite"])
            st.dataframe(matrix, use_container_width=True)

            st.markdown("**Ce qui pèse dans la régression logistique**")
            coefficients = predictor.get_logistic_coefficients()
            figure = px.bar(coefficients, x="Coefficient", y="Variable", orientation="h",
                            color_discrete_sequence=["#805236"])
            st.plotly_chart(figure, use_container_width=True)
            st.caption("Coefficients sur variables standardisées : signe positif ou négatif associé à la probabilité prédite. Ce ne sont pas des relations causales.")

            st.markdown("**Importance des variables dans la forêt aléatoire**")
            st.bar_chart(predictor.get_feature_importances().set_index("Variable"), color="#C49A70")
            st.caption("Importance par réduction d'impureté ; elle ne prouve pas qu'une variable cause la réussite.")

            st.markdown("**Deux façons de réviser, à budget égal**")
            paired = sim_df["maitrise_min_adaptative"] - sim_df["maitrise_min_lineaire"]
            a, b, c = st.columns(3)
            a.metric("Minimum moyen — linéaire", f"{sim_df['maitrise_min_lineaire'].mean():.1%}")
            b.metric("Minimum moyen — adaptatif", f"{sim_df['maitrise_min_adaptative'].mean():.1%}")
            c.metric("Différence moyenne", f"{paired.mean() * 100:+.1f} pts")
            st.caption(f"Sur {len(paired)} profils simulés : {int((paired > 0).sum())} améliorés, {int((paired < 0).sum())} dégradés, {int((paired == 0).sum())} inchangés.")
            st.caption("La maîtrise simulée est une variable construite par le simulateur ; cette comparaison dépend de ses hypothèses.")
            st.download_button("Exporter les métriques du laboratoire", table.to_csv(index=False).encode("utf-8-sig"),
                               "experience_ml.csv", "text/csv")
