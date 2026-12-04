from dataclasses import dataclass

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from src.models.schemas import SectionSchema


@dataclass(frozen=True)
class RetrievedPassage:
    """Passage de cours retrouvé par recherche lexicale TF-IDF et similarité cosinus."""

    section_id: int | None
    section_title: str
    content: str
    page_start: int | None
    page_end: int | None
    score: float


class RetrievalService:
    """Moteur local NLP/RAG basé sur TF-IDF et similarité cosinus."""

    def search(
        self,
        query: str,
        sections: list[SectionSchema],
        top_k: int = 3,
    ) -> list[RetrievedPassage]:
        if not sections or top_k <= 0:
            return []

        cleaned_query = query.strip()
        if not cleaned_query:
            return [self._to_passage(sec, 0.0) for sec in sections[:top_k]]

        corpus = [f"{sec.title}\n{sec.content}" for sec in sections]
        try:
            vectorizer = TfidfVectorizer(
                lowercase=True,
                strip_accents="unicode",
                ngram_range=(1, 2),
                sublinear_tf=True,
            )
            matrix = vectorizer.fit_transform([*corpus, cleaned_query])
            doc_vectors = matrix[:-1]
            query_vector = matrix[-1]
            scores = cosine_similarity(query_vector, doc_vectors).flatten()
        except ValueError:
            return [self._to_passage(sec, 0.0) for sec in sections[:top_k]]

        ranked = sorted(
            zip(sections, scores, strict=True),
            key=lambda item: float(item[1]),
            reverse=True,
        )

        if all(float(score) <= 0.0 for _, score in ranked):
            return [self._to_passage(sec, 0.0) for sec in sections[:top_k]]

        return [
            self._to_passage(sec, round(float(score), 4))
            for sec, score in ranked[:top_k]
        ]

    @staticmethod
    def _to_passage(section: SectionSchema, score: float) -> RetrievedPassage:
        return RetrievedPassage(
            section_id=section.id,
            section_title=section.title,
            content=section.content,
            page_start=section.page_start,
            page_end=section.page_end,
            score=score,
        )
