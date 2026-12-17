"""Split on page, clause and sentence boundaries with a bounded token window."""

import re
from datetime import UTC, datetime
from typing import Protocol

from ..config import Settings
from ..schemas.document import Chunk, Document
from .pdf_processor import InvalidPDF, extract_pages


class OffsetTokenizer(Protocol):
    def offsets(self, text: str) -> list[tuple[int, int]]: ...


def split_page(text: str, tokenizer: OffsetTokenizer, size: int, overlap: int) -> list[str]:
    """Slice original strings via tokenizer offsets rather than decoding subword IDs."""
    text = re.sub(r"\n(?!\d+[.)]\s|Điều\s+\d|Mục\s+\d|[A-ZĐÀ-Ỹ]{3,})", " ", text)
    spans = tokenizer.offsets(text)
    parts = []
    start = 0
    while start < len(spans):
        end = min(start + size, len(spans))
        if end < len(spans):
            floor = start + max(overlap + 1, int(size * 0.65))
            # Prefer clause boundaries, then complete sentences. Avoid tiny trailing chunks.
            for pattern in (r"\n", r"[.!?;]\s"):
                cut = next(
                    (
                        i
                        for i in range(end, floor - 1, -1)
                        if re.search(pattern, text[spans[i - 1][1] - 1 : spans[i][0] + 1])
                    ),
                    None,
                )
                if cut is not None:
                    end = cut
                    break
        content = text[spans[start][0] : spans[end - 1][1]].strip()
        if content:
            parts.append(content)
        if end == len(spans):
            break
        start = end - overlap
    return parts


def make_document(
    data: bytes,
    doc_id: str,
    name: str,
    sample: bool,
    tokenizer: OffsetTokenizer,
    settings: Settings,
) -> tuple[Document, list[Chunk]]:
    pages = extract_pages(data)
    chunks = []
    for number, page in enumerate(pages, 1):
        parts = split_page(page, tokenizer, settings.chunk_size, settings.chunk_overlap)
        for index, content in enumerate(parts, 1):
            chunks.append(
                Chunk(
                    chunk_id=f"{doc_id}-p{number}-c{index}",
                    doc_id=doc_id,
                    doc_name=name,
                    page_number=number,
                    content=content,
                    is_sample=sample,
                )
            )
    if not chunks:
        raise InvalidPDF("Không trích xuất được văn bản từ tài liệu.")
    summary = Document(
        doc_id=doc_id,
        doc_name=name,
        page_count=len(pages),
        chunk_count=len(chunks),
        is_sample=sample,
        indexed_at=datetime.now(UTC),
    )
    return summary, chunks
