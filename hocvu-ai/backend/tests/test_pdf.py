import pymupdf
import pytest

from app.services.chunking import make_document, split_page
from app.services.pdf_processor import InvalidPDF, extract_pages
from app.services.text_preprocessing import normalize


def test_normalize_identifier():
    assert normalize("  HV\u00adBL01   ") == "HV-BL01"


def test_page_metadata(pdf, settings, model):
    summary, chunks = make_document(pdf, "doc", "Bảo lưu.pdf", False, model, settings)
    assert summary.page_count == 3
    assert {c.page_number for c in chunks if "HV-BL01" in c.content} == {2}
    assert all(
        "DỮ LIỆU MINH HỌA" not in c.content and "Trang 1 / 3" not in c.content for c in chunks
    )
    assert "học tập" in extract_pages(pdf)[1]


def test_long_sentence_and_overlap(model):
    text = " ".join(str(i) for i in range(950))
    parts = split_page(text, model, 80, 12)
    assert len(parts) > 10 and parts[-1].endswith("949")
    assert all(len(model.offsets(p)) <= 81 for p in parts)
    assert set(parts[0].split()) & set(parts[1].split())


def test_blank_page():
    with pymupdf.open() as pdf:
        pdf.new_page()
        with pytest.raises(InvalidPDF, match="lớp văn bản"):
            extract_pages(pdf.tobytes())


@pytest.mark.parametrize("payload", [b"hello", b"%PDF-damaged"])
def test_invalid_pdf(payload):
    with pytest.raises(InvalidPDF):
        extract_pages(payload)
