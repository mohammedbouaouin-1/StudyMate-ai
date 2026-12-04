import hashlib
import re
import uuid
from dataclasses import dataclass, field
from pathlib import Path

import pymupdf

SUPPORTED_EXTENSIONS = {".pdf", ".txt", ".md"}
MIN_EXTRACTABLE_CHARS = 50


class DocumentError(Exception):
    pass


class DocumentValidationError(DocumentError):
    pass


class UnreadableDocumentError(DocumentError):
    pass


@dataclass(frozen=True)
class PageContent:
    page_number: int
    text: str


@dataclass(frozen=True)
class TocEntry:
    level: int
    title: str
    page_number: int


@dataclass(frozen=True)
class ExtractedDocument:
    name: str
    local_path: Path
    full_text: str
    pages: list[PageContent] = field(default_factory=list)
    toc: list[TocEntry] = field(default_factory=list)

    @property
    def char_count(self) -> int:
        return len(self.full_text)

    @property
    def page_count(self) -> int:
        return len(self.pages)


class DocumentService:
    def __init__(self, upload_dir: Path, max_file_size_mb: int = 20) -> None:
        self.upload_dir = Path(upload_dir)
        self.max_file_size_bytes = max_file_size_mb * 1024 * 1024
        self.upload_dir.mkdir(parents=True, exist_ok=True)

    def find_duplicate(self, data: bytes, documents) -> int | None:
        """Compare les fichiers importés par contenu, même si leur nom a changé."""
        self._validate_size(len(data))
        fingerprint = hashlib.sha256(data).digest()
        root = self.upload_dir.resolve()
        for document in documents:
            try:
                path = Path(document.local_path).resolve()
                if not path.is_relative_to(root) or not path.is_file():
                    continue
                if path.stat().st_size != len(data):
                    continue
                with path.open("rb") as source:
                    if hashlib.file_digest(source, "sha256").digest() == fingerprint:
                        return document.id
            except OSError:
                continue
        return None

    def save_uploaded_bytes(self, filename: str, data: bytes) -> Path:
        self._validate_filename(filename)
        self._validate_size(len(data))
        if Path(filename).suffix.lower() == ".pdf" and b"%PDF-" not in data[:1024]:
            raise DocumentValidationError("Ce fichier ne semble pas être un PDF valide.")

        safe_stem = re.sub(r"[^a-zA-Z0-9_-]+", "_", Path(filename).stem).strip("_") or "document"
        extension = Path(filename).suffix.lower()
        unique_name = f"{safe_stem}_{uuid.uuid4().hex[:8]}{extension}"
        destination = self.upload_dir / unique_name
        try:
            destination.write_bytes(data)
        except OSError as exc:
            destination.unlink(missing_ok=True)
            raise DocumentError(
                f"Impossible d'enregistrer le fichier sur le disque : {exc.strerror or exc}"
            ) from exc
        return destination

    def extract_document(self, file_path: Path, display_name: str | None = None) -> ExtractedDocument:
        path = Path(file_path)
        if not path.exists() or not path.is_file():
            raise DocumentValidationError(f"Fichier introuvable : {path.name}")

        self._validate_filename(path.name)
        self._validate_size(path.stat().st_size)

        extension = path.suffix.lower()
        if extension == ".pdf":
            pages, toc = self._extract_pdf(path)
        else:
            pages, toc = self._extract_text_file(path)

        full_text = "\n\n".join(page.text for page in pages if page.text).strip()
        if len(full_text) < MIN_EXTRACTABLE_CHARS:
            raise UnreadableDocumentError(
                "Aucun texte exploitable détecté (fichier vide ou PDF scanné nécessitant de l'OCR)."
            )

        return ExtractedDocument(
            name=display_name or path.name,
            local_path=path,
            full_text=full_text,
            pages=pages,
            toc=toc,
        )

    def _validate_filename(self, filename: str) -> None:
        extension = Path(filename).suffix.lower()
        if extension not in SUPPORTED_EXTENSIONS:
            allowed = ", ".join(sorted(SUPPORTED_EXTENSIONS))
            raise DocumentValidationError(
                f"Format non pris en charge ({extension or 'inconnu'}). Formats acceptés : {allowed}."
            )

    def _validate_size(self, size_bytes: int) -> None:
        if size_bytes == 0:
            raise DocumentValidationError("Le fichier importé est vide.")
        if size_bytes > self.max_file_size_bytes:
            limit_mb = self.max_file_size_bytes // (1024 * 1024)
            raise DocumentValidationError(
                f"Fichier trop volumineux (limite maximale : {limit_mb} Mo)."
            )

    def _extract_pdf(self, path: Path) -> tuple[list[PageContent], list[TocEntry]]:
        pages: list[PageContent] = []
        toc: list[TocEntry] = []

        try:
            with pymupdf.open(path) as pdf:
                for level, title, page_num in pdf.get_toc(simple=True):
                    clean_title = self.clean_text(str(title))
                    if clean_title and page_num >= 1:
                        toc.append(TocEntry(level=level, title=clean_title, page_number=page_num))

                for index, page in enumerate(pdf, start=1):
                    raw_text = page.get_text("text") or ""
                    pages.append(PageContent(page_number=index, text=self.clean_text(raw_text)))
        except Exception as exc:
            raise UnreadableDocumentError("Impossible de lire ce PDF. Il est peut-être protégé ou endommagé.") from exc

        return pages, toc

    def _extract_text_file(self, path: Path) -> tuple[list[PageContent], list[TocEntry]]:
        raw_bytes = path.read_bytes()
        try:
            raw_text = raw_bytes.decode("utf-8")
        except UnicodeDecodeError:
            raw_text = raw_bytes.decode("latin-1", errors="replace")

        return [PageContent(page_number=1, text=self.clean_text(raw_text))], []

    @staticmethod
    def clean_text(text: str) -> str:
        if not text:
            return ""
        normalized = text.replace("\r\n", "\n").replace("\r", "\n")
        normalized = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", normalized)
        lines = [re.sub(r"[ \t]+", " ", line).strip() for line in normalized.split("\n")]
        collapsed = "\n".join(lines)
        return re.sub(r"\n{3,}", "\n\n", collapsed).strip()
