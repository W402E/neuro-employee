# -*- coding: utf-8 -*-
"""Битые файлы и лимиты: понятный отказ вместо падения."""
import pymupdf as fitz
import pytest

import document_io


class FakeUpload:
    def __init__(self, name, data):
        self.name = name
        self.data = data

    def getvalue(self):
        return self.data


def make_pdf(text=None, pages=1):
    document = fitz.open()
    try:
        for _ in range(pages):
            page = document.new_page()
            if text:
                page.insert_text((72, 72), text)
        return document.tobytes()
    finally:
        document.close()


def test_detect_format_by_signature():
    assert document_io.detect_format(b"%PDF-1.7\n...") == "pdf"
    assert document_io.detect_format(b"\xff\xd8\xff\xe0") == "jpeg"
    assert document_io.detect_format(b"\x89PNG\r\n\x1a\n") == "png"
    assert document_io.detect_format(b"II*\x00") == "tiff"
    assert document_io.detect_format(b"RIFF\x00\x00\x00\x00WEBP") == "webp"
    assert document_io.detect_format(b"not a document") is None


def test_empty_file_is_explained():
    with pytest.raises(document_io.DocumentError) as problem:
        document_io.read_document(FakeUpload("empty.pdf", b""))
    assert problem.value.code == "empty_file"


def test_not_a_document_is_explained():
    with pytest.raises(document_io.DocumentError) as problem:
        document_io.read_document(FakeUpload("fake.pdf", b"hello, not a document"))
    assert problem.value.code == "unsupported_type"


def test_truncated_pdf_is_explained():
    truncated = b"%PDF-1.4\n1 0 obj\n<< /Type /Catalog >>\n"
    with pytest.raises(document_io.DocumentError) as problem:
        document_io.read_document(FakeUpload("broken.pdf", truncated))
    assert problem.value.code in ("broken_file", "empty_pdf")


def test_too_large_is_refused(monkeypatch):
    monkeypatch.setattr(document_io.settings, "max_upload_mb", lambda: 1)
    big = b"%PDF-1.4\n" + b"x" * (1024 * 1024 + 16)
    with pytest.raises(document_io.DocumentError) as problem:
        document_io.read_document(FakeUpload("big.pdf", big))
    assert problem.value.code == "too_large"


def test_too_many_pages_is_refused(monkeypatch, tmp_path):
    data = make_pdf(pages=limits_pages())
    monkeypatch.setattr(document_io.settings, "temp_dir", lambda: str(tmp_path))
    with pytest.raises(document_io.DocumentError) as problem:
        document_io.read_document(FakeUpload("many.pdf", data))
    assert problem.value.code == "too_many_pages"
    assert list(tmp_path.iterdir()) == []


def limits_pages():
    import limits
    return limits.MAX_PAGES + 1


def test_pdf_text_is_read_and_temp_removed(monkeypatch, tmp_path):
    data = make_pdf("Document text for the reading test 1234567890")
    monkeypatch.setattr(document_io.settings, "temp_dir", lambda: str(tmp_path))
    pages, name, needs_ocr, path = document_io.read_document(FakeUpload("doc.jpg", data))
    try:
        assert name == "doc.jpg"
        assert pages and "Document text" in pages[0]["text"]
        assert needs_ocr is False
        assert path and path.endswith(".pdf")
        assert path.startswith(str(tmp_path))
    finally:
        document_io.drop_temp(path)
    assert not list(tmp_path.iterdir())


def test_missing_extension_is_ignored_on_pdf(monkeypatch, tmp_path):
    data = make_pdf("Second document text 0987654321")
    monkeypatch.setattr(document_io.settings, "temp_dir", lambda: str(tmp_path))
    pages, _name, _needs_ocr, path = document_io.read_document(FakeUpload("noext", data))
    try:
        assert pages and "Second document" in pages[0]["text"]
    finally:
        document_io.drop_temp(path)
