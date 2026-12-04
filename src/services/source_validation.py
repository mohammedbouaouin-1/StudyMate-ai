"""Vérifications simples des références produites par un modèle de langage."""
from src.models.schemas import RAGAnswerPayload


def validate_citations(
    response: RAGAnswerPayload, passages: list[tuple[str, str]]
) -> RAGAnswerPayload:
    """Écarte les titres inventés, sans prétendre vérifier la vérité de la réponse."""
    available = {title.strip().casefold(): title for title, _ in passages}
    citations = []
    for title in response.citations:
        original = available.get(title.strip().casefold())
        if original is not None and original not in citations:
            citations.append(original)
    grounded = response.grounded and bool(citations)
    return response.model_copy(update={"citations": citations, "grounded": grounded})


def verified_excerpt(excerpt: str | None, context: str) -> str | None:
    """Ne conserve que les extraits présents dans le contexte envoyé au modèle."""
    if not excerpt or not excerpt.strip():
        return None
    normalized_excerpt = " ".join(excerpt.split()).casefold()
    normalized_context = " ".join(context.split()).casefold()
    if normalized_excerpt in normalized_context:
        return excerpt
    return None
