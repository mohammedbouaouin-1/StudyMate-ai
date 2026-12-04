from src.models.schemas import SectionSchema, TopicSchema, TopicStatsSchema
from src.services.knowledge_map import STATUS_COLORS, build_knowledge_map


def section(identifier, title):
    return SectionSchema(id=identifier, document_id=1, title=title, content="Texte", order_index=identifier)


def topic(identifier, section_id):
    return TopicSchema(id=identifier, document_id=1, section_id=section_id, name=f"Notion {identifier}")


def test_hierarchy_and_counts():
    nodes = build_knowledge_map("Cours", [section(1, "Chapitre")], [topic(1, 1), topic(2, 1), topic(3, None)], [])
    by_id = {node.id: node for node in nodes}
    assert by_id["course"].value == 3
    assert by_id["section_1"].value == 2
    assert by_id["topic_1"].parent == "section_1"
    assert by_id["topic_3"].parent == "section_unassigned"
    assert by_id["topic_3"].color == STATUS_COLORS["non_evaluee"]


def test_status_filter_and_real_results():
    stats = [TopicStatsSchema(topic_id=1, topic_name="Notion 1", attempts_count=5,
                             correct_count=1, success_rate=0.2, status="a_revoir")]
    nodes = build_knowledge_map("Cours", [section(1, "Chapitre")], [topic(1, 1), topic(2, 1)], stats, "a_revoir")
    assert [node.id for node in nodes] == ["course", "section_1", "topic_1"]
    assert nodes[-1].color == STATUS_COLORS["a_revoir"]
    assert "1/5" in nodes[-1].detail
    assert nodes[0].value == 1


def test_empty_and_missing_section():
    assert build_knowledge_map("Cours", [], [], []) == []
    nodes = build_knowledge_map("Cours", [], [topic(1, 42)], [])
    assert nodes[-1].parent == "section_unassigned"
