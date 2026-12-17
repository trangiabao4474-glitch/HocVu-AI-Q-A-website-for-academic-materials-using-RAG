"""Page-local PDF extraction. MuPDF calls must not run concurrently in threads."""

import re
from collections import Counter
from threading import Lock

import pymupdf

from .text_preprocessing import normalize

_PDF_LOCK = Lock()
_PAGE = re.compile(r"^(?:trang|page)\s+\d+(?:\s*/\s*\d+)?$", re.I)


class InvalidPDF(ValueError):
    """A malformed, encrypted or image-only upload."""


def extract_pages(data: bytes) -> list[str]:
    """Remove only repeated margin lines, preserving empty page positions."""
    if not data.startswith(b"%PDF-"):
        raise InvalidPDF("Tệp tải lên không phải PDF hợp lệ.")
    pages: list[list[tuple[str, str]]] = []
    counts: Counter[tuple[str, str]] = Counter()
    with _PDF_LOCK:
        try:
            with pymupdf.open(stream=data, filetype="pdf") as pdf:
                if pdf.needs_pass:
                    raise InvalidPDF("PDF được bảo vệ bằng mật khẩu.")
                for page in pdf:
                    lines = []
                    height = page.rect.height
                    for _, y0, _, y1, raw, _, kind in page.get_text("blocks", sort=True):
                        if kind:
                            continue
                        zone = (
                            "top" if y1 < height * 0.08 else "bottom" if y0 > height * 0.91 else ""
                        )
                        for line in raw.splitlines():
                            text = normalize(line)
                            if text and not (zone and _PAGE.fullmatch(text)):
                                lines.append((zone, text))
                    counts.update(set(lines))
                    pages.append(lines)
        except InvalidPDF:
            raise
        except (RuntimeError, ValueError, pymupdf.FileDataError) as exc:
            raise InvalidPDF("Không thể đọc cấu trúc tệp PDF.") from exc
    result = []
    for lines in pages:
        kept = [
            line
            for zone, line in lines
            if not (zone and counts[zone, line] >= max(2, len(pages) * 0.6))
        ]
        result.append("\n".join(kept or [line for _, line in lines]))
    if not any(re.search(r"\w", page) for page in result):
        raise InvalidPDF("PDF không có lớp văn bản đọc được. Vui lòng dùng PDF có văn bản.")
    return result
