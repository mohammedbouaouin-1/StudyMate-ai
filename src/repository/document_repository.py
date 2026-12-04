import sqlite3
from pathlib import Path

from src.models.schemas import DocumentSchema, SectionSchema, TopicSchema
from src.repository.database import Database
from src.services.content_service import ParsedSection
from src.services.document_service import ExtractedDocument


class DocumentRepository:
    def __init__(self, db: Database) -> None:
        self.db = db

    def save_processed_document(
        self,
        extracted: ExtractedDocument,
        sections: list[ParsedSection],
        initial_topics: list[tuple[int, str]],
    ) -> int:
        with self.db.connect() as conn:
            cursor = conn.execute(
                """
                INSERT INTO documents (name, local_path, extraction_status, char_count)
                VALUES (?, ?, 'ok', ?)
                """,
                (extracted.name, str(extracted.local_path), extracted.char_count),
            )
            document_id = int(cursor.lastrowid)

            section_id_by_order: dict[int, int] = {}
            for section in sections:
                sec_cursor = conn.execute(
                    """
                    INSERT INTO sections (
                        document_id, title, content, order_index, page_start, page_end
                    )
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        document_id,
                        section.title,
                        section.content,
                        section.order_index,
                        section.page_start,
                        section.page_end,
                    ),
                )
                section_id_by_order[section.order_index] = int(sec_cursor.lastrowid)

            for section_order, topic_name in initial_topics:
                conn.execute(
                    """
                    INSERT OR IGNORE INTO topics (document_id, section_id, name)
                    VALUES (?, ?, ?)
                    """,
                    (document_id, section_id_by_order.get(section_order), topic_name),
                )

            return document_id

    def list_documents(self) -> list[DocumentSchema]:
        with self.db.connect() as conn:
            rows = conn.execute(
                """
                SELECT id, name, local_path, imported_at, extraction_status, char_count
                FROM documents
                ORDER BY id DESC
                """
            ).fetchall()
        return [self._row_to_document(row) for row in rows]

    def get_document(self, document_id: int) -> DocumentSchema | None:
        with self.db.connect() as conn:
            row = conn.execute(
                """
                SELECT id, name, local_path, imported_at, extraction_status, char_count
                FROM documents
                WHERE id = ?
                """,
                (document_id,),
            ).fetchone()
        return self._row_to_document(row) if row else None

    def get_sections(self, document_id: int) -> list[SectionSchema]:
        with self.db.connect() as conn:
            rows = conn.execute(
                """
                SELECT id, document_id, title, content, order_index, page_start, page_end
                FROM sections
                WHERE document_id = ?
                ORDER BY order_index ASC
                """,
                (document_id,),
            ).fetchall()
        return [
            SectionSchema(
                id=row["id"],
                document_id=row["document_id"],
                title=row["title"],
                content=row["content"],
                order_index=row["order_index"],
                page_start=row["page_start"],
                page_end=row["page_end"],
            )
            for row in rows
        ]

    def get_topics(self, document_id: int) -> list[TopicSchema]:
        with self.db.connect() as conn:
            rows = conn.execute(
                """
                SELECT id, document_id, section_id, name
                FROM topics
                WHERE document_id = ?
                ORDER BY id ASC
                """,
                (document_id,),
            ).fetchall()
        return [
            TopicSchema(
                id=row["id"],
                document_id=row["document_id"],
                section_id=row["section_id"],
                name=row["name"],
            )
            for row in rows
        ]

    def add_topic(self, document_id: int, name: str, section_id: int | None = None) -> int | None:
        cleaned = name.strip()
        if len(cleaned) < 2:
            raise ValueError("Le nom d'une notion doit contenir au moins 2 caractères.")

        with self.db.connect() as conn:
            try:
                cursor = conn.execute(
                    """
                    INSERT INTO topics (document_id, section_id, name)
                    VALUES (?, ?, ?)
                    """,
                    (document_id, section_id, cleaned[:120]),
                )
                return int(cursor.lastrowid)
            except sqlite3.IntegrityError:
                return None

    def delete_topic(self, topic_id: int) -> None:
        with self.db.connect() as conn:
            conn.execute("DELETE FROM topics WHERE id = ?", (topic_id,))

    def delete_document(self, document_id: int, remove_file: bool = True) -> bool:
        document = self.get_document(document_id)
        if document is None:
            return False

        with self.db.connect() as conn:
            conn.execute("DELETE FROM documents WHERE id = ?", (document_id,))

        if remove_file:
            local_file = Path(document.local_path)
            if local_file.exists() and local_file.is_file():
                local_file.unlink(missing_ok=True)

        return True

    def count_totals(self) -> dict[str, int]:
        with self.db.connect() as conn:
            docs = conn.execute("SELECT COUNT(*) FROM documents").fetchone()[0]
            quizzes = conn.execute("SELECT COUNT(*) FROM quizzes").fetchone()[0]
            topics = conn.execute("SELECT COUNT(*) FROM topics").fetchone()[0]
        return {"documents": int(docs), "quizzes": int(quizzes), "topics": int(topics)}

    @staticmethod
    def _row_to_document(row: sqlite3.Row) -> DocumentSchema:
        return DocumentSchema(
            id=row["id"],
            name=row["name"],
            local_path=row["local_path"],
            imported_at=row["imported_at"],
            extraction_status=row["extraction_status"],
            char_count=row["char_count"],
        )
