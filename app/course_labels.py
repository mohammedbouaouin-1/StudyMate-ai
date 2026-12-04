"""Libellés des cours : distingue les fichiers portant le même nom."""
from src.repository.document_repository import DocumentRepository


def document_labels(doc_repo: DocumentRepository) -> dict[int, str]:
    documents = doc_repo.list_documents()
    counts: dict[str, int] = {}
    for doc in documents:
        counts[doc.name] = counts.get(doc.name, 0) + 1
    return {
        doc.id: f"#{doc.id} — {doc.name}" if counts[doc.name] > 1 else doc.name
        for doc in documents
        if doc.id is not None
    }
