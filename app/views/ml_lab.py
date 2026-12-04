"""Expériences sur données simulées, séparées du suivi des étudiants."""
import pandas as pd
import plotly.express as px
import streamlit as st

from src.ml.model import MasteryPredictor
from src.ml.simulator import compare_revision_strategies, generate_training_dataset


def render_ml_lab() -> None:
    st.divider()
    with st.expander("Le laboratoire du carnet — expériences ML"):
        st.caption("Ce laboratoire utilise uniquement des étudiants fictifs. Il ne mesure pas l'efficacité réelle de StudyMate.")
        left, right = st.columns(2)
        students = left.select_slider("Nombre de profils simulés", options=[40, 80, 120], value=40)
        seed = right.number_input("Graine de reproductibilité", min_value=0, max_value=9999, value=42, step=1)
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
                            color_discrete_sequence=["#9D762E"])
            figure.update_layout(font={"family": "Manrope, Trebuchet MS, sans-serif", "color": "#352D22"})
            st.plotly_chart(figure, use_container_width=True)
            st.caption("Coefficients sur variables standardisées : signe positif ou négatif associé à la probabilité prédite. Ce ne sont pas des relations causales.")

            st.markdown("**Importance des variables dans la forêt aléatoire**")
            st.bar_chart(predictor.get_feature_importances().set_index("Variable"), color="#E7C573")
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
