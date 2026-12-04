from src.models.schemas import RAGAnswerPayload
from src.services.source_validation import validate_citations, verified_excerpt


def test_unknown_citations_are_removed():
    response = RAGAnswerPayload(answer="Réponse exemple", key_takeaway="Résumé", citations=["Inconnue"])
    result = validate_citations(response, [("Python", "Les listes")])
    assert result.citations == []
    assert not result.grounded


def test_valid_citations_are_normalized_and_deduplicated():
    response = RAGAnswerPayload(answer="Réponse exemple", key_takeaway="Résumé", citations=[" python ", "Python", "Inconnue"])
    result = validate_citations(response, [("Python", "Les listes")])
    assert result.citations == ["Python"]
    assert result.grounded


def test_excerpt_must_appear_in_context():
    assert verified_excerpt("Les listes Python", "Les listes\nPython sont modifiables.") == "Les listes Python"
    assert verified_excerpt("Les listes sont immuables", "Les listes Python sont modifiables.") is None
    assert verified_excerpt(None, "texte") is None
