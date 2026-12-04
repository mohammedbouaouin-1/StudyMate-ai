"""Carte hiérarchique : uniquement les liens enregistrés dans le cours."""
from dataclasses import dataclass

from src.models.schemas import SectionSchema, TopicSchema, TopicStatsSchema


STATUS_LABELS = {
    "non_evaluee": "Pas encore évaluée",
    "a_revoir": "À reprendre",
    "en_progression": "En cours",
    "plutot_maitrisee": "Plutôt maîtrisée",
}

STATUS_COLORS = {
    "non_evaluee": "#E8DFC9",
    "a_revoir": "#B66A50",
    "en_progression": "#E6BB59",
    "plutot_maitrisee": "#86A080",
}


@dataclass(frozen=True)
class KnowledgeNode:
    id: str
    parent: str
    label: str
    value: int
    color: str
    detail: str


def build_knowledge_map(
    course_name: str,
    sections: list[SectionSchema],
    topics: list[TopicSchema],
    stats: list[TopicStatsSchema],
    status_filter: str | None = None,
) -> list[KnowledgeNode]:
    """Un secteur par notion ; la taille représente un nombre, pas un score."""
    stats_by_id = {item.topic_id: item for item in stats}
    section_by_id = {section.id: section for section in sections if section.id is not None}
    groups = {}
    for topic in topics:
        if topic.id is None:
            continue
        result = stats_by_id.get(topic.id)
        status = result.status if result else "non_evaluee"
        if status_filter is not None and status != status_filter:
            continue
        section_id = topic.section_id if topic.section_id in section_by_id else None
        groups.setdefault(section_id, []).append((topic, result, status))

    total = sum(len(group) for group in groups.values())
    if not total:
        return []

    nodes = [KnowledgeNode("course", "", course_name, total, "#D8AD52",
                           f"{total} notion(s)")]
    for section_id, group in groups.items():
        parent = f"section_{section_id}" if section_id is not None else "section_unassigned"
        title = section_by_id[section_id].title if section_id is not None else "Sans chapitre associé"
        nodes.append(KnowledgeNode(parent, "course", title, len(group), "#F1D79B",
                                   f"{len(group)} notion(s)"))
        for topic, result, status in group:
            detail = STATUS_LABELS[status]
            if result and result.attempts_count:
                detail += f" · {result.correct_count}/{result.attempts_count} bonnes réponses"
                if result.attempts_count < 3:
                    detail += " · peu de réponses"
            nodes.append(KnowledgeNode(f"topic_{topic.id}", parent, topic.name, 1,
                                       STATUS_COLORS[status], detail))
    return nodes
