"""Planning : les notions à travailler et les fiches arrivées à échéance."""
from datetime import UTC, date, datetime, timedelta

import pandas as pd
import streamlit as st

from app.navigation import go_to
from src.repository.document_repository import DocumentRepository
from src.repository.flashcard_repository import FlashcardRepository
from src.repository.quiz_repository import QuizRepository
from src.services.analytics_service import AnalyticsService
from src.services.spaced_repetition import SpacedRepetitionService


def render_planning_view(
    doc_repo: DocumentRepository,
    quiz_repo: QuizRepository,
    analytics: AnalyticsService,
) -> None:
    documents = {doc.id: doc.name for doc in doc_repo.list_documents() if doc.id is not None}
    if not documents:
        st.info("Importez un cours pour créer votre planning de révision.")
        return

    options = [None, *documents]
    doc_id = st.selectbox(
        "Cours", options, format_func=lambda identifier: documents.get(identifier, "Tous les cours")
    )
    topic_stats = analytics.get_topic_stats(document_id=doc_id)
    schedule = SpacedRepetitionService().build_schedule(topic_stats, now=datetime.now(UTC))
    today = date.today()
    reviews = FlashcardRepository(quiz_repo.db).get_reviews()

    selected_documents = [doc_id] if doc_id is not None else list(documents)
    topic_docs = {}
    question_ids = set()
    question_docs = {}
    for identifier in selected_documents:
        for topic in doc_repo.get_topics(identifier):
            topic_docs[topic.id] = identifier
        for question in quiz_repo.get_flashcards_for_document(identifier):
            question_ids.add(question.id)
            question_docs[question.id] = identifier

    due_topics = [item for item in schedule if item.days_until_due <= 0]
    due_cards = [qid for qid in question_ids if qid not in reviews or reviews[qid].due_date <= today]
    columns = st.columns(3)
    columns[0].metric("Notions à réviser", len(due_topics))
    columns[1].metric("Fiches à réviser", len(due_cards))
    columns[2].metric("Notions planifiées", len(schedule) - len(due_topics))

    left, right = st.columns(2)
    if left.button("Réviser mes fiches", type="primary", disabled=not due_cards, use_container_width=True):
        st.session_state["flashcard_target_doc"] = question_docs[min(due_cards)]
        go_to("Fiches de révision")

    if right.button("Préparer une courte séance", use_container_width=True):
        go_to("Rendez-vous")

    st.subheader("Les sept prochains jours")
    week = [today + timedelta(days=i) for i in range(7)]
    rows = []
    for day in week:
        count_topics = sum(max(today, item.next_review_date.date()) == day for item in schedule)
        count_cards = sum(
            max(today, reviews[qid].due_date) == day if qid in reviews else day == today
            for qid in question_ids
        )
        rows.append({"Date": day.isoformat(), "Notions": count_topics, "Fiches": count_cards})
    with st.expander("Voir la répartition de la semaine"):
        st.bar_chart(pd.DataFrame(rows).set_index("Date"), color=["#9D762E", "#E7C573"])
    st.caption("Les révisions en retard sont regroupées sur aujourd'hui.")

    st.subheader("Les rendez-vous avec vos notions")
    scope = st.radio("Afficher", ["À réviser", "7 prochains jours", "Toutes"], horizontal=True)
    visible = [
        item for item in schedule
        if scope == "Toutes" or item.days_until_due <= (0 if scope == "À réviser" else 7)
    ]
    if not visible:
        st.success("Aucune notion à réviser dans cette période.")
    if len(visible) > 5:
        page = st.number_input("Page", min_value=1, max_value=(len(visible) + 4) // 5, step=1, key="planning_page")
    else:
        page = 1
    for item in visible[(page - 1) * 5:page * 5]:
        with st.container(border=True):
            left, right = st.columns([3, 1], vertical_alignment="center")
            left.text(item.topic_name)
            left.caption(f"{item.due_label} · {item.next_review_date:%d/%m/%Y}")
            if item.topic_id in topic_docs and right.button("Réviser", key=f"plan_{item.topic_id}", use_container_width=True):
                st.session_state["quiz_target"] = {
                    "doc_id": topic_docs[item.topic_id],
                    "topic": item.topic_name,
                }
                go_to("Générer un quiz")

    if schedule:
        export = pd.DataFrame([
            {"Notion": item.topic_name, "Date": item.next_review_date.date().isoformat(),
             "État": item.due_label} for item in schedule
        ])
        st.download_button("Exporter le planning (CSV)", export.to_csv(index=False).encode("utf-8-sig"),
                           "planning_studymate.csv", "text/csv")
    st.caption("Planning des notions estimé à partir des résultats de quiz ; échéances des fiches calculées par SM-2.")
