import re
from dataclasses import dataclass

from src.services.document_service import ExtractedDocument, PageContent, TocEntry

HEADING_PATTERNS = (
    re.compile(r"^#{1,3}\s+(.{3,100})$"),
    re.compile(
        r"^(?:chapitre|chapter|partie|section|module)\s+[\dIVXLCM]+[\s:.\-–—]+(.{2,100})$",
        re.IGNORECASE,
    ),
    re.compile(r"^(\d{1,2}\.\s+[A-ZÀ-Ÿ][^\n]{2,90})$"),
)


@dataclass(frozen=True)
class ParsedSection:
    title: str
    content: str
    order_index: int
    page_start: int | None = None
    page_end: int | None = None


class ContentService:
    def __init__(self, max_section_chars: int = 4000, chunk_overlap: int = 300) -> None:
        self.max_section_chars = max_section_chars
        self.chunk_overlap = chunk_overlap

    def build_sections(self, document: ExtractedDocument) -> list[ParsedSection]:
        sections = self._split_by_toc(document.pages, document.toc)
        if not sections:
            sections = self._split_by_headings(document.pages)
        if not sections:
            sections = self._split_by_chunks(document.full_text, document.page_count)
        return self._enforce_max_section_size(sections)

    def extract_initial_topics(self, sections: list[ParsedSection]) -> list[tuple[int, str]]:
        seen: set[str] = set()
        topics: list[tuple[int, str]] = []

        for section in sections:
            cleaned_name = self.normalize_topic_name(section.title)
            if not cleaned_name:
                continue
            key = cleaned_name.casefold()
            if key not in seen:
                seen.add(key)
                topics.append((section.order_index, cleaned_name))

        return topics

    def split_into_chunks(
        self, text: str, max_chars: int | None = None, overlap: int | None = None
    ) -> list[str]:
        limit = max_chars or self.max_section_chars
        step_overlap = overlap if overlap is not None else self.chunk_overlap
        cleaned = text.strip()
        if not cleaned:
            return []
        if len(cleaned) <= limit:
            return [cleaned]

        chunks: list[str] = []
        start = 0
        while start < len(cleaned):
            end = min(start + limit, len(cleaned))
            if end < len(cleaned):
                split_pos = cleaned.rfind("\n", start + limit // 2, end)
                if split_pos == -1:
                    split_pos = cleaned.rfind(" ", start + limit // 2, end)
                if split_pos != -1:
                    end = split_pos

            chunk = cleaned[start:end].strip()
            if chunk:
                chunks.append(chunk)
            if end >= len(cleaned):
                break
            start = max(start + 1, end - step_overlap)

        return chunks

    def _split_by_toc(
        self, pages: list[PageContent], toc: list[TocEntry]
    ) -> list[ParsedSection]:
        if not pages or not toc:
            return []

        min_level = min(entry.level for entry in toc)
        top_entries = [entry for entry in toc if entry.level == min_level]
        if len(top_entries) < 2:
            return []

        page_map = {page.page_number: page.text for page in pages}
        max_page = max(page_map)
        sections: list[ParsedSection] = []

        for idx, entry in enumerate(top_entries):
            start_page = max(1, min(entry.page_number, max_page))
            if idx + 1 < len(top_entries):
                next_page = max(start_page, top_entries[idx + 1].page_number - 1)
                end_page = min(next_page, max_page)
            else:
                end_page = max_page

            body = "\n\n".join(
                page_map[p] for p in range(start_page, end_page + 1) if page_map.get(p)
            ).strip()
            if body:
                sections.append(
                    ParsedSection(
                        title=entry.title[:120],
                        content=body,
                        order_index=len(sections) + 1,
                        page_start=start_page,
                        page_end=end_page,
                    )
                )

        return sections

    def _split_by_headings(self, pages: list[PageContent]) -> list[ParsedSection]:
        sections: list[ParsedSection] = []
        current_title: str | None = None
        current_lines: list[str] = []
        start_page: int | None = None
        end_page: int | None = None

        for page in pages:
            for line in page.text.split("\n"):
                stripped = line.strip()
                if not stripped:
                    if current_lines:
                        current_lines.append("")
                    continue

                detected = self._match_heading(stripped)
                if detected:
                    if current_title and current_lines:
                        body = "\n".join(current_lines).strip()
                        if len(body) >= 30:
                            sections.append(
                                ParsedSection(
                                    title=current_title[:120],
                                    content=body,
                                    order_index=len(sections) + 1,
                                    page_start=start_page,
                                    page_end=end_page,
                                )
                            )
                    current_title = detected
                    current_lines = []
                    start_page = page.page_number
                    end_page = page.page_number
                else:
                    if current_title is None:
                        current_title = "Introduction"
                        start_page = page.page_number
                    current_lines.append(stripped)
                    end_page = page.page_number

        if current_title and current_lines:
            body = "\n".join(current_lines).strip()
            if len(body) >= 30:
                sections.append(
                    ParsedSection(
                        title=current_title[:120],
                        content=body,
                        order_index=len(sections) + 1,
                        page_start=start_page,
                        page_end=end_page,
                    )
                )

        return sections if len(sections) >= 2 else []

    def _split_by_chunks(self, full_text: str, page_count: int) -> list[ParsedSection]:
        chunks = self.split_into_chunks(full_text)
        return [
            ParsedSection(
                title=f"Section {idx}",
                content=chunk,
                order_index=idx,
                page_start=1 if page_count == 1 else None,
                page_end=page_count if page_count == 1 else None,
            )
            for idx, chunk in enumerate(chunks, start=1)
        ]

    def _enforce_max_section_size(self, sections: list[ParsedSection]) -> list[ParsedSection]:
        normalized: list[ParsedSection] = []
        for section in sections:
            if len(section.content) <= self.max_section_chars:
                normalized.append(
                    ParsedSection(
                        title=section.title,
                        content=section.content,
                        order_index=len(normalized) + 1,
                        page_start=section.page_start,
                        page_end=section.page_end,
                    )
                )
            else:
                sub_chunks = self.split_into_chunks(section.content)
                for part_idx, chunk in enumerate(sub_chunks, start=1):
                    normalized.append(
                        ParsedSection(
                            title=f"{section.title} (partie {part_idx})"[:120],
                            content=chunk,
                            order_index=len(normalized) + 1,
                            page_start=section.page_start,
                            page_end=section.page_end,
                        )
                    )
        return normalized

    @staticmethod
    def _match_heading(line: str) -> str | None:
        if len(line) > 100 or line.endswith("."):
            return None
        for pattern in HEADING_PATTERNS:
            match = pattern.match(line)
            if match:
                return match.group(1).strip() if match.lastindex else line.strip()
        return None

    @staticmethod
    def normalize_topic_name(title: str) -> str:
        cleaned = re.sub(r"^\s*\d+(?:\.\d+)*\s*[\.\-\):]\s*", "", title).strip()
        cleaned = re.sub(r"\s*\(partie\s+\d+\)\s*$", "", cleaned, flags=re.IGNORECASE).strip()
        cleaned = re.sub(r"\s+", " ", cleaned)
        return cleaned[:120]
