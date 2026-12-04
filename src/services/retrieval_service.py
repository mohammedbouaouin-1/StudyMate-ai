"""Recherche locale des passages d'un cours, sans modèle externe."""
import re
from dataclasses import dataclass
from unicodedata import combining, normalize

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from src.models.schemas import SectionSchema


# Une petite liste explicite : ne pas supprimer les négations ni les termes techniques.
STOP_WORDS = frozenset("""
a au aux avec ce ces cet cette dans de des du elle en est et il ils je
la le les leur leurs lui ma mais me mes moi mon nous on ou par pour
qu que quel quelle quelles quels qui quoi sa se ses son sur ta te tes
toi ton tu un une vos votre vous y comment pourquoi explique expliquer
peux pouvez merci stp
""".split())


def tokenize(text: str) -> list[str]:
    folded = normalize("NFKD", text.casefold())
    text = "".join(char for char in folded if not combining(char))
    return [word for word in re.findall(r"\b\w+\b", text) if word not in STOP_WORDS]


@dataclass(frozen=True)
class RetrievedPassage:
    section_id: int | None
    section_title: str
    content: str
    page_start: int | None
    page_end: int | None
    score: float


def split_passages(text: str, size: int = 1000, overlap: int = 120) -> list[str]:
    """Fenêtres de mots bornées, avec un léger recouvrement pour garder le sens."""
    words = text.split()
    if not words:
        return []
    chunks = []
    start = 0
    while start < len(words):
        end = start
        length = 0
        while end < len(words) and (end == start or length + len(words[end]) + 1 <= size):
            length += len(words[end]) + 1
            end += 1
        chunks.append(" ".join(words[start:end]))
        if end == len(words):
            break
        next_start = end
        length = 0
        while next_start > start + 1 and length + len(words[next_start - 1]) + 1 <= overlap:
            next_start -= 1
            length += len(words[next_start]) + 1
        start = next_start
    return chunks


class RetrievalService:
    """TF-IDF sur des passages courts plutôt que sur des sections entières."""

    def search(self, query: str, sections: list[SectionSchema], top_k: int = 3) -> list[RetrievedPassage]:
        if top_k <= 0 or not tokenize(query):
            return []
        chunks = []
        for section in sections:
            for chunk in split_passages(section.content):
                chunks.append((section, chunk))
        if not chunks:
            return []

        vectorizer = TfidfVectorizer(
            tokenizer=tokenize,
            token_pattern=None,
            lowercase=False,
            ngram_range=(1, 2),
            sublinear_tf=True,
        )
        try:
            matrix = vectorizer.fit_transform([f"{section.title} {chunk}" for section, chunk in chunks])
            question = vectorizer.transform([query])
            scores = cosine_similarity(question, matrix).flatten()
        except ValueError:
            return []

        ranked = sorted(zip(chunks, scores, strict=True), key=lambda item: -float(item[1]))
        passages = []
        seen = set()
        for (section, chunk), score in ranked:
            if score <= 0:
                break
            # Le recouvrement ne doit pas produire plusieurs copies du même texte.
            key = " ".join(tokenize(chunk))
            if key in seen:
                continue
            seen.add(key)
            passage = RetrievedPassage(
                section_id=section.id,
                section_title=section.title,
                content=chunk,
                page_start=section.page_start,
                page_end=section.page_end,
                score=float(score),
            )
            passages.append(passage)
            if len(passages) == top_k:
                break
        return passages
