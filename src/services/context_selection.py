"""Prépare un contexte borné et garde les références réellement transmises."""
from dataclasses import replace

from src.models.schemas import SectionSchema
from src.services.retrieval_service import RetrievedPassage


def select_course_context(sections: list[SectionSchema], max_chars: int) -> tuple[str, set[int]]:
    """Répartit le budget entre chapitres plutôt que de couper la fin du cours."""
    available = [section for section in sections if section.content.strip()]
    if max_chars <= 0 or not available:
        return "", set()
    # Si le budget est trop court pour tout couvrir, échantillonner tout le cours.
    count = min(len(available), max(1, max_chars // 300))
    if count < len(available):
        if count == 1:
            available = available[:1]
        else:
            available = [available[round(i * (len(available) - 1) / (count - 1))] for i in range(count)]
    blocks = []
    included = set()
    remaining = max_chars
    for index, section in enumerate(available):
        allowance = remaining // (len(available) - index)
        heading = f"## {section.title[:150]}\n"
        if allowance <= len(heading) + 2:
            continue
        body = section.content.strip()[:allowance - len(heading) - 2]
        block = heading + body
        blocks.append(block)
        remaining -= len(block) + 2
        if section.id is not None:
            included.add(section.id)
    return "\n\n".join(blocks), included


def fit_rag_passages(passages: list[RetrievedPassage], max_chars: int) -> list[RetrievedPassage]:
    """Ne retient que les passages qui entrent dans le budget du prompt RAG."""
    selected = []
    remaining = max_chars
    for passage in passages:
        title = passage.section_title[:150]
        overhead = len(f"[Section : {title}]\n") + 2
        if remaining <= overhead:
            break
        content = passage.content.strip()[:remaining - overhead]
        if not content:
            continue
        selected.append(replace(passage, section_title=title, content=content))
        remaining -= overhead + len(content)
    return selected
