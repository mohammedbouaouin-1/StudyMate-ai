from types import SimpleNamespace

import pytest

from src.services.document_service import DocumentService, DocumentValidationError


def test_duplicate_content_even_with_different_filename(tmp_path):
    service = DocumentService(tmp_path / "uploads")
    data = b"Un cours de Python"
    path = service.save_uploaded_bytes("cours.txt", data)
    documents = [SimpleNamespace(id=7, local_path=str(path))]
    assert service.find_duplicate(data, documents) == 7
    assert service.find_duplicate(b"Autre cours", documents) is None


def test_duplicate_check_ignores_files_outside_uploads(tmp_path):
    service = DocumentService(tmp_path / "uploads")
    outside = tmp_path / "outside.txt"
    outside.write_bytes(b"Contenu")
    assert service.find_duplicate(b"Contenu", [SimpleNamespace(id=1, local_path=str(outside))]) is None


def test_fake_pdf_rejected_before_save(tmp_path):
    service = DocumentService(tmp_path / "uploads")
    with pytest.raises(DocumentValidationError):
        service.save_uploaded_bytes("faux.pdf", b"Ce fichier est du texte.")
    assert list(service.upload_dir.iterdir()) == []
