from src.models.schemas import SectionSchema
from src.services.retrieval_service import RetrievalService


def section(identifier, title, content):
    return SectionSchema(
        id=identifier, document_id=1, order_index=identifier,
        title=title, content=content, page_start=1, page_end=1,
    )


def test_only_matching_sections():
    sections = [section(1, "Python", "Les listes Python"), section(2, "SQL", "Tables")]
    results = RetrievalService().search("Python", sections)
    assert [result.section_id for result in results] == [1]
    assert results[0].score > 0


def test_unknown_query():
    assert RetrievalService().search("astronomie", [section(1, "SQL", "Tables")]) == []


def test_blank_query():
    assert RetrievalService().search("  ", [section(1, "SQL", "Tables")]) == []


def test_empty_corpus_and_zero_limit():
    service = RetrievalService()
    assert service.search("SQL", []) == []
    assert service.search("SQL", [section(1, "SQL", "Tables")], top_k=0) == []


def test_accents():
    sections = [section(1, "Base", "table"), section(2, "Réseau", "réseau réseau")]
    assert RetrievalService().search("reseau", sections, top_k=1)[0].section_id == 2


def test_no_indexable_words():
    assert RetrievalService().search("SQL", [section(1, "!", "?")]) == []
