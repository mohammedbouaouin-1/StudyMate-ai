import html

import streamlit as st

from app.styles import priority_pill_html, render_html, render_stat_strip
from src.repository.attempt_repository import AttemptRepository
from src.repository.document_repository import DocumentRepository
from src.services.analytics_service import AnalyticsService
from src.services.recommendation_service import RecommendationService


def render_dashboard_view(
    doc_repo: DocumentRepository,
    attempt_repo: AttemptRepository,
    analytics_service: AnalyticsService,
    recommender: RecommendationService,
) -> None:
    totals = doc_repo.count_totals()
    overview = analytics_service.get_overview()
    topic_stats = analytics_service.get_topic_stats()

    render_stat_strip(
        [
            (
                "Cours importés",
                str(totals["documents"]),
                f"{totals['topics']} notion(s) indexée(s)",
            ),
            (
                "Score moyen",
                f"{overview.average_score:.1f} %" if overview.attempts_count else "—",
                f"Record : {overview.best_score:.1f} %"
                if overview.attempts_count
                else "Aucune session",
            ),
            (
                "Sessions",
                str(overview.attempts_count),
                f"{overview.total_answers} question(s) traitée(s)",
            ),
            (
                "À retravailler",
                str(overview.to_review_count),
                f"{overview.mastered_count} acquise(s) · {overview.in_progress_count} en cours",
            ),
        ]
    )

    if totals["documents"] == 0:
        render_html(
            """
            <div class="sm-card-focus">
                <div class="sm-kicker" style="margin-bottom:0.35rem;">Premiers pas</div>
                <strong style="font-size:1.15rem;">Votre carnet d'étude est prêt.</strong>
                <div class="sm-meta" style="margin-top:0.4rem;">
                    Importez un support de cours (PDF, TXT ou Markdown) pour extraire les chapitres
                    et générer votre premier quiz personnalisé.
                </div>
            </div>
            """
        )
        if st.button("Importer mon premier cours", type="primary"):
            st.session_state["current_page"] = "Mes cours"
            st.rerun()
        return

    col_left, col_right = st.columns([3, 2], gap="large")

    with col_left:
        st.subheader("À réviser en priorité")
        recs = recommender.recommend_next_revisions(topic_stats=topic_stats, top_k=3)
        if not recs:
            st.info("Ajoutez des notions à vos cours pour activer les recommandations.")
        else:
            top_rec = recs[0]
            top_pill = priority_pill_html(top_rec.priority_score, top_rec.status)
            render_html(
                f"""
                <div class="sm-card-focus">
                    <div style="display:flex; justify-content:space-between; align-items:center; gap:0.6rem; flex-wrap:wrap;">
                        <span class="sm-kicker" style="margin-bottom:0;">Recommandation principale</span>
                        <div>
                            {top_pill}
                            <span class="sm-pill sm-pill-stone">Niveau {html.escape(top_rec.suggested_difficulty)}</span>
                        </div>
                    </div>
                    <div class="sm-serif" style="font-size:1.3rem; font-weight:600; margin-top:0.45rem;">
                        {html.escape(top_rec.topic_name)}
                    </div>
                    <div class="sm-meta" style="margin-top:0.35rem;">
                        {html.escape(top_rec.reason)}
                    </div>
                </div>
                """
            )
            if st.button("Préparer un quiz", type="primary", key="dash_quick_quiz"):
                st.session_state["current_page"] = "Générer un quiz"
                st.rerun()

            for idx, rec in enumerate(recs[1:], start=2):
                pill = priority_pill_html(rec.priority_score, rec.status)
                render_html(
                    f"""
                    <div class="sm-card" style="margin-top:0.6rem;">
                        <div style="display:flex; justify-content:space-between; align-items:center; gap:0.5rem; flex-wrap:wrap;">
                            <strong>{idx}. {html.escape(rec.topic_name)}</strong>
                            <div>
                                {pill}
                                <span class="sm-pill sm-pill-stone">{html.escape(rec.suggested_difficulty)}</span>
                            </div>
                        </div>
                        <div class="sm-meta">{html.escape(rec.reason)}</div>
                    </div>
                    """
                )

    with col_right:
        st.subheader("Maîtrise globale")
        evaluated = [t for t in topic_stats if t.attempts_count > 0]
        mastery_pct = (
            round(sum(t.success_rate for t in evaluated) / len(evaluated) * 100.0, 1)
            if evaluated
            else 0.0
        )
        render_html(
            f"""
            <div class="sm-card">
                <div style="display:flex; justify-content:space-between; align-items:baseline;">
                    <span style="font-weight:600;">Progression moyenne</span>
                    <span class="sm-serif" style="font-size:1.35rem; font-weight:600;">{mastery_pct:.1f} %</span>
                </div>
                <div class="sm-bar-track">
                    <div class="sm-bar-fill" style="width:{min(max(mastery_pct, 2.0), 100.0):.1f}%;"></div>
                </div>
                <div class="sm-meta">
                    {len(evaluated)} notion(s) évaluée(s) sur {len(topic_stats)} au total.
                </div>
            </div>
            """
        )

        st.subheader("Sessions récentes")
        recent = attempt_repo.list_attempts()[:4]
        if not recent:
            st.info("Aucune session enregistrée pour l'instant.")
        else:
            for attempt in recent:
                pill_cls = (
                    "sm-pill-sage"
                    if attempt.score >= 80
                    else ("sm-pill-ochre" if attempt.score >= 50 else "sm-pill-crimson")
                )
                duration = f"{attempt.duration_seconds:.0f} s" if attempt.duration_seconds else "—"
                render_html(
                    f"""
                    <div class="sm-card" style="padding:0.9rem 1.1rem;">
                        <div style="display:flex; justify-content:space-between; align-items:center; gap:0.5rem;">
                            <strong>{html.escape(attempt.document_name)}</strong>
                            <span class="sm-pill {pill_cls}">{attempt.score:.0f} %</span>
                        </div>
                        <div class="sm-meta">
                            Quiz #{attempt.quiz_id} · {attempt.correct_answers}/{attempt.total_questions} justes · {duration}
                        </div>
                    </div>
                    """
                )
