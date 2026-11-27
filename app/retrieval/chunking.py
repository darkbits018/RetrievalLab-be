from dataclasses import dataclass
import re

from app.core.config import settings
from app.schemas.document import PageSpan


@dataclass(frozen=True)
class TextChunk:
    index: int
    text: str
    start_char: int
    end_char: int
    section_path: tuple[str, ...] = ()
    source_pages: tuple[int, ...] = ()


def chunk_text(text: str, size: int | None = None, overlap: int | None = None,
               page_spans: list[PageSpan] | None = None) -> list[TextChunk]:
    """Chunk within detected sections and carry heading context with each chunk."""
    size = size or settings.chunk_size
    overlap = settings.chunk_overlap if overlap is None else overlap
    if size < 1 or overlap < 0 or overlap >= size:
        raise ValueError("Chunk size must be positive and overlap must be in [0, size).")
    heading_re = re.compile(r"^\s*(#{1,6})\s+(.+?)\s*#*\s*$")
    lines = text.splitlines(keepends=True)
    sections: list[tuple[int, int, tuple[str, ...]]] = []
    heading_stack: list[str] = []
    active_start = 0
    offset = 0
    for line in lines:
        match = heading_re.match(line.rstrip("\r\n"))
        if match:
            if offset > active_start:
                sections.append((active_start, offset, tuple(heading_stack)))
            level = len(match.group(1))
            heading_stack = heading_stack[:level - 1]
            heading_stack.append(match.group(2).strip())
            active_start = offset
        offset += len(line)
    if active_start < len(text):
        sections.append((active_start, len(text), tuple(heading_stack)))
    if not sections and text:
        sections = [(0, len(text), ())]

    chunks: list[TextChunk] = []
    for section_start, section_end, section_path in sections:
        start = section_start
        while start < section_end:
            end = min(start + size, section_end)
            if end < section_end:
                boundary = text.rfind(" ", start + size // 2, end)
                if boundary > start:
                    end = boundary
            raw = text[start:end]
            body = raw.strip()
            if body:
                actual_start = start + len(raw) - len(raw.lstrip())
                actual_end = end - (len(raw) - len(raw.rstrip()))
                source_pages = tuple(sorted({
                    span.page_number for span in (page_spans or [])
                    if actual_start < span.end_char and actual_end > span.start_char
                }))
                chunks.append(TextChunk(len(chunks), body, actual_start, actual_end, section_path, source_pages))
            if end >= section_end:
                break
            start = max(start + 1, end - overlap)
    return chunks
