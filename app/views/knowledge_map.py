"""Le fil des connaissances : une carte à explorer et des notions à retravailler."""
import html

import plotly.graph_objects as go
import streamlit as st

from app.navigation import go_to
from app.styles import render_stat_strip
from src.repository.document_repository import DocumentRepository
from src.services.analytics_service import AnalyticsService
from src.services.knowledge_map import STATUS_LABELS, build_knowledge_map


def render_knowledge_map(doc_repo: DocumentRepository, analytics: AnalyticsService) -> None:
    documents = {doc.id: doc.name for doc in doc_repo.list_documents() if doc.id is not None}
    if not documents:
        st.info("Votre carte se dessinera à partir de votre premier cours.")
        return

    doc_id = st.selectbox("Quel cours souhaitez-vous explorer ?", list(documents),
                          format_func=lambda identifier: f"#{identifier} · {documents[identifier]}")
    sections = doc_repo.get_sections(doc_id)
    topics = doc_repo.get_topics(doc_id)
    stats = analytics.get_topic_stats(document_id=doc_id)
    if not topics:
        st.info("Ce cours n'a pas encore de notions. Ajoutez-en dans Mes cours.")
        return

    stats_by_id = {item.topic_id: item for item in stats}
    status_by_id = {
        topic.id: stats_by_id[topic.id].status if topic.id in stats_by_id else "non_evaluee"
        for topic in topics
    }
    render_stat_strip([
        (label, str(sum(value == status for value in status_by_id.values())), "Notions")
        for status, label in STATUS_LABELS.items()
    ])

    scope = st.selectbox("Regarder seulement", [None, *STATUS_LABELS],
                         format_func=lambda value: STATUS_LABELS.get(value, "Toutes les notions"))
    nodes = build_knowledge_map(documents[doc_id], sections, topics, stats, scope)
    if not nodes:
        st.info("Aucune notion dans cette catégorie.")
        return

    st.caption("Cliquez sur un secteur pour explorer un chapitre. Le centre permet de revenir en arrière.")
    figure = go.Figure(go.Sunburst(
        ids=[node.id for node in nodes],
        parents=[node.parent for node in nodes],
        labels=[html.escape(node.label) for node in nodes],
        values=[node.value for node in nodes],
        branchvalues="total",
        marker={"colors": [node.color for node in nodes], "line": {"color": "#FFF9EF", "width": 2}},
        customdata=[html.escape(node.detail) for node in nodes],
        hovertemplate="%{label}<br>%{customdata}<extra></extra>",
        insidetextorientation="radial",
    ))
    figure.update_layout(
        height=480, margin={"l": 8, "r": 8, "t": 8, "b": 8},
        paper_bgcolor="rgba(0,0,0,0)", font={"family": "Manrope, Trebuchet MS, sans-serif", "color": "#352D22"},
        uniformtext={"minsize": 10, "mode": "hide"},
    )
    st.plotly_chart(figure, use_container_width=True, config={"displayModeBar": False})
    st.caption("Chaque secteur extérieur représente une notion. Les couleurs reflètent les résultats des quiz, pas une mesure certaine de maîtrise.")

    visible_ids = {node.id for node in nodes}
    by_id = {topic.id: topic for topic in topics if f"topic_{topic.id}" in visible_ids}
    topic_id = st.selectbox("Ouvrir une notion", list(by_id),
                           format_func=lambda identifier: by_id[identifier].name)
    topic = by_id[topic_id]
    result = stats_by_id.get(topic_id)
    with st.container(border=True):
        st.subheader(topic.name)
        st.caption(STATUS_LABELS[status_by_id[topic_id]])
        if result and result.attempts_count:
            st.progress(result.success_rate, text=f"{result.correct_count}/{result.attempts_count} bonnes réponses")
            st.caption(f"Confiance indicative : {analytics.confidence_label(result.attempts_count)}")
        else:
            st.write("Cette notion n'a pas encore été évaluée.")
        section = next((item for item in sections if item.id == topic.section_id), None)
        if section:
            with st.expander("Revenir au passage du cours"):
                st.text(section.content[:2000])
        if st.button("Travailler cette notion", type="primary"):
            st.session_state["quiz_target"] = {
                "doc_id": doc_id, "topic": topic.name,
                "difficulty": analytics.suggest_difficulty(
                    result.attempts_count if result else 0, result.success_rate if result else 0.0
                ),
            }
            go_to("Générer un quiz")
    st.caption("Les liens indiquent l'appartenance à un chapitre, jamais une relation de causalité ou de prérequis supposée.")
