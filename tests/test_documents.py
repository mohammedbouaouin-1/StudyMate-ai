from pathlib import Path

import pymupdf
import pytest

from src.repository.database import Database
from src.repository.document_repository import DocumentRepository
from src.services.content_service import ContentService
from src.services.document_service import (
    DocumentService,
    DocumentValidationError,
    UnreadableDocumentError,
)


def _create_sample_pdf(path: Path, pages_text: list[str], with_toc: bool = False) -> Path:
    doc = pymupdf.open()
    for text in pages_text:
        page = doc.new_page()
        if text:
            page.insert_text((72, 72), text, fontsize=11)
    if with_toc:
        doc.set_toc(
            [
                [1, "1. Introduction au Machine Learning", 1],
                [1, "2. Apprentissage Supervise", 2],
            ]
        )
    doc.save(path)
    doc.close()
    return path


def test_extract_pdf_with_toc_and_build_sections(tmp_path: Path) -> None:
    pdf_path = _create_sample_pdf(
        tmp_path / "cours_ml.pdf",
        [
            "Le Machine Learning permet aux systemes d'apprendre automatiquement a partir de donnees.",
            "En apprentissage supervise, le modele apprend a partir d'exemples etiquetes (X, y).",
        ],
        with_toc=True,
    )

    doc_service = DocumentService(upload_dir=tmp_path / "uploads")
    extracted = doc_service.extract_document(pdf_path)

    assert extracted.page_count == 2
    assert len(extracted.toc) == 2
    assert "Machine Learning" in extracted.full_text

    content_service = ContentService()
    sections = content_service.build_sections(extracted)
    topics = content_service.extract_initial_topics(sections)

    assert len(sections) == 2
    assert sections[0].title == "1. Introduction au Machine Learning"
    assert sections[0].page_start == 1
    assert sections[1].page_start == 2
    assert [name for _, name in topics] == [
        "Introduction au Machine Learning",
        "Apprentissage Supervise",
    ]


def test_reject_scanned_or_empty_pdf(tmp_path: Path) -> None:
    empty_pdf = _create_sample_pdf(tmp_path / "scan.pdf", ["", ""])
    doc_service = DocumentService(upload_dir=tmp_path / "uploads")

    with pytest.raises(UnreadableDocumentError):
        doc_service.extract_document(empty_pdf)


def test_reject_unsupported_extension_and_oversized_file(tmp_path: Path) -> None:
    doc_service = DocumentService(upload_dir=tmp_path / "uploads", max_file_size_mb=1)

    with pytest.raises(DocumentValidationError):
        doc_service.save_uploaded_bytes("cours.docx", b"contenu")

    with pytest.raises(DocumentValidationError):
        doc_service.save_uploaded_bytes("gros.txt", b"A" * (1024 * 1024 + 10))


def test_extract_markdown_and_detect_headings(tmp_path: Path) -> None:
    md_content = (
        "# Reseaux de neurones\n"
        "Un reseau de neurones artificiels est compose de couches connectees entre elles.\n\n"
        "# Retropropagation\n"
        "La retropropagation du gradient ajuste les poids pour minimiser la fonction de perte.\n"
    )
    doc_service = DocumentService(upload_dir=tmp_path / "uploads")
    saved_path = doc_service.save_uploaded_bytes("deep_learning.md", md_content.encode("utf-8"))
    extracted = doc_service.extract_document(saved_path, display_name="deep_learning.md")

    content_service = ContentService()
    sections = content_service.build_sections(extracted)

    assert len(sections) == 2
    assert sections[0].title == "Reseaux de neurones"
    assert sections[1].title == "Retropropagation"


def test_document_repository_full_lifecycle(tmp_path: Path) -> None:
    db = Database(tmp_path / "studymate.db")
    db.initialize()
    repo = DocumentRepository(db)

    doc_service = DocumentService(upload_dir=tmp_path / "uploads")
    saved_path = doc_service.save_uploaded_bytes(
        "cours.txt",
        (
            b"1. Statistiques descriptives\n"
            b"La moyenne, la mediane et l'ecart-type resument la distribution des donnees.\n\n"
            b"2. Probabilites conditionnelles\n"
            b"Le theoreme de Bayes permet de mettre a jour une probabilite a partir d'observations.\n"
        ),
    )
    extracted = doc_service.extract_document(saved_path, display_name="cours.txt")

    content_service = ContentService()
    sections = content_service.build_sections(extracted)
    initial_topics = content_service.extract_initial_topics(sections)

    doc_id = repo.save_processed_document(extracted, sections, initial_topics)

    assert len(repo.list_documents()) == 1
    assert len(repo.get_sections(doc_id)) == 2
    assert len(repo.get_topics(doc_id)) == 2

    # Ajout et gestion des doublons de notions
    new_topic_id = repo.add_topic(doc_id, "Théorème de Bayes")
    assert new_topic_id is not None
    assert repo.add_topic(doc_id, "Théorème de Bayes") is None

    repo.delete_topic(new_topic_id)
    assert len(repo.get_topics(doc_id)) == 2

    # Suppression en cascade + suppression du fichier local
    assert repo.delete_document(doc_id, remove_file=True) is True
    assert repo.get_document(doc_id) is None
    assert repo.get_sections(doc_id) == []
    assert repo.get_topics(doc_id) == []
    assert not saved_path.exists()
