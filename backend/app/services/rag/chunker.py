"""Semantic-friendly policy text chunking with overlap and heading attribution."""

from dataclasses import dataclass
import re
from typing import Optional

from app.services.rag.text_extractor import ExtractedPage

HEADING_PATTERN = re.compile(r"^(?:#{1,4}\s+.+|[A-Z0-9][A-Z0-9\s:/&-]{3,70})$")


@dataclass(frozen=True)
class TextChunk:
    """Chunk ready for embedding generation and storage."""

    chunk_index: int
    content: str
    char_count: int
    token_estimate: int
    page_number: Optional[int]
    section_heading: Optional[str]


def _detect_heading(paragraph: str) -> Optional[str]:
    first_line = paragraph.splitlines()[0].strip() if paragraph else ""
    if HEADING_PATTERN.match(first_line) and len(first_line) <= 100:
        return first_line.lstrip("#").strip()
    return None


def _split_oversized_block(block: str, max_chars: int, overlap: int) -> list[str]:
    """Split a long paragraph along sentence boundaries or fixed windows with overlap."""
    sentences = re.split(r"(?<=[.!?])\s+", block)
    parts: list[str] = []
    current = ""

    for sentence in sentences:
        if len(sentence) > max_chars:
            if current:
                parts.append(current.strip())
                current = ""
            step = max(1, max_chars - overlap)
            for start in range(0, len(sentence), step):
                parts.append(sentence[start : start + max_chars].strip())
            continue

        candidate = f"{current} {sentence}".strip() if current else sentence
        if len(candidate) <= max_chars:
            current = candidate
        else:
            if current:
                parts.append(current.strip())
            tail = current[-overlap:].strip() if overlap > 0 and current else ""
            current = f"{tail} {sentence}".strip() if tail else sentence

    if current.strip():
        parts.append(current.strip())
    return parts


def split_pages_into_chunks(
    pages: list[ExtractedPage],
    *,
    chunk_size: int = 700,
    chunk_overlap: int = 120,
) -> list[TextChunk]:
    """Split cleaned extracted pages into overlapping chunks preserving page and heading metadata."""
    safe_size = max(150, chunk_size)
    safe_overlap = max(0, min(chunk_overlap, safe_size // 2))

    chunks: list[TextChunk] = []
    chunk_index = 0
    active_heading: Optional[str] = None

    for page in pages:
        paragraphs = [p.strip() for p in re.split(r"\n{2,}", page.text) if p.strip()]
        buffer = ""

        def flush_buffer(text_val: str) -> None:
            nonlocal chunk_index
            cleaned = text_val.strip()
            if not cleaned:
                return
            word_est = max(1, int(round(len(cleaned.split()) * 1.3)))
            chunks.append(
                TextChunk(
                    chunk_index=chunk_index,
                    content=cleaned,
                    char_count=len(cleaned),
                    token_estimate=word_est,
                    page_number=page.page_number,
                    section_heading=active_heading,
                )
            )
            chunk_index += 1

        for para in paragraphs:
            maybe_heading = _detect_heading(para)
            if maybe_heading and len(para.splitlines()) == 1:
                if buffer:
                    flush_buffer(buffer)
                    buffer = ""
                active_heading = maybe_heading
                buffer = para
                continue

            if len(para) > safe_size:
                if buffer:
                    flush_buffer(buffer)
                    buffer = ""
                for sub_piece in _split_oversized_block(para, safe_size, safe_overlap):
                    flush_buffer(sub_piece)
                continue

            candidate = f"{buffer}\n\n{para}".strip() if buffer else para
            if len(candidate) <= safe_size:
                buffer = candidate
            else:
                flush_buffer(buffer)
                overlap_prefix = (
                    buffer[-safe_overlap:].strip()
                    if safe_overlap > 0 and len(buffer) > safe_overlap
                    else ""
                )
                buffer = f"{overlap_prefix}\n\n{para}".strip() if overlap_prefix else para

        if buffer:
            flush_buffer(buffer)

    return chunks
