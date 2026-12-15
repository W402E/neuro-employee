# -*- coding: utf-8 -*-
"""Журнал: есть код, тип и длительность; нет текста документа и персональных данных."""
import logging

import pymupdf as fitz
import pytest

import document_io


class FakeUpload:
    def __init__(self, name, data):
        self.name = name
        self.data = data

    def getvalue(self):
        return self.data


def make_pdf(text):
    document = fitz.open()
    try:
        page = document.new_page()
        page.insert_text((72, 72), text)
        return document.tobytes()
    finally:
        document.close()


def test_log_has_no_document_text(monkeypatch, caplog, tmp_path):
    monkeypatch.setattr(document_io.settings, "temp_dir", lambda: str(tmp_path))
    pdf = make_pdf("INN 7707083893 SNILS 11223344595 document text")
    caplog.clear()
    with caplog.at_level(logging.INFO, logger="neuro_employee.document"):
        pages, _name, _needs_ocr, path = document_io.read_document(
            FakeUpload("secret_7707083893.pdf", pdf))
        document_io.drop_temp(path)
    assert pages
    log_text = caplog.text
    assert "document_read" in log_text
    assert "type=pdf" in log_text
    assert "pages=1" in log_text
    assert "7707083893" not in log_text
    assert "11223344595" not in log_text
    assert "secret_" not in log_text


def test_error_log_has_code_not_content(caplog):
    caplog.clear()
    with caplog.at_level(logging.WARNING, logger="neuro_employee.document"):
        with pytest.raises(document_io.DocumentError):
            document_io.read_document(FakeUpload("secret.txt", b"7707083893 not a document"))
    log_text = caplog.text
    assert "document_error" in log_text
    assert "code=unsupported_type" in log_text
    assert "7707083893" not in log_text
    assert "secret" not in log_text
