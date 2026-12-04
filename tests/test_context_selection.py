from src.models.schemas import SectionSchema
from src.services.context_selection import fit_rag_passages, select_course_context
from src.services.retrieval_service import RetrievedPassage, RetrievalService, split_passages


def section(identifier, title, content):
    return SectionSchema(id=identifier, document_id=1, order_index=identifier,
                         title=title, content=content)


def test_late_passage_is_retrieved():
    text = " ".join(["Introduction au système."] * 160) + " La rétropropagation calcule les gradients."
    result = RetrievalService().search("rétropropagation", [section(1, "Cours", text)], top_k=1)
    assert result and "rétropropagation calcule les gradients" in result[0].content
    assert len(result[0].content) <= 1000


def test_generic_words_do_not_trigger_answer():
    assert RetrievalService().search("Comment expliquer les au du ?", [section(1, "SQL", "Les tables et les colonnes")]) == []


def test_repeated_passages_are_not_returned_twice():
    result = RetrievalService().search("gradient", [
        section(1, "Chapitre A", "Calcul du gradient"),
        section(2, "Chapitre B", "Calcul du gradient"),
    ])
    assert len(result) == 1


def test_split_keeps_all_words_and_finishes():
    words = [f"mot{i}" for i in range(300)]
    chunks = split_passages(" ".join(words), size=100, overlap=20)
    assert all(len(chunk) <= 100 for chunk in chunks)
    assert set(words) == {word for chunk in chunks for word in chunk.split()}


def test_context_covers_end_of_course_and_budget():
    sections = [section(i, f"Chapitre {i}", "Texte " * 1000) for i in range(1, 11)]
    context, included = select_course_context(sections, 1200)
    assert len(context) <= 1200
    assert 1 in included and 10 in included
    assert "Chapitre 10" in context


def test_context_handles_empty_course():
    assert select_course_context([], 1200) == ("", set())


def test_rag_budget_keeps_only_sent_passages():
    passages = [RetrievedPassage(i, f"Chapitre {i}", "Texte " * 200, 1, 2, 0.5)
                for i in range(1, 4)]
    selected = fit_rag_passages(passages, 300)
    assert len(selected) == 1
    prompt_context = "\n\n".join(f"[Section : {p.section_title}]\n{p.content.strip()}" for p in selected)
    assert len(prompt_context) <= 300
