import pymupdf
import pytest

from app.rag import ingest


def make_pdf(path, pages=2):
    doc = pymupdf.open()
    for _ in range(pages):
        page = doc.new_page()
        page.insert_text((72, 72), "hello")
    doc.save(path)
    doc.close()


def test_rejects_too_many_pdf_pages(tmp_path, monkeypatch):
    path = tmp_path / "big.pdf"
    make_pdf(path, pages=2)
    monkeypatch.setattr(ingest, "MAX_PDF_PAGES", 1)

    with pytest.raises(ValueError, match="页数"):
        ingest.parse_file(path)


def test_rejects_too_large_text(tmp_path, monkeypatch):
    path = tmp_path / "big.txt"
    path.write_text("x" * 20, encoding="utf-8")
    monkeypatch.setattr(ingest, "MAX_DOC_CHARS", 10)

    with pytest.raises(ValueError, match="字符"):
        ingest.parse_file(path)