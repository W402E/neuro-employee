# -*- coding: utf-8 -*-
"""Конструктор документов: шаблоны, поля, DOCX/PDF и журнал."""
import io
from datetime import date

import pymupdf
from docx import Document

from services import docgen

DEMO_FIELDS = [
    {"field": "адрес", "value": "ул. Ленина, 12", "page": 1, "line": 2,
     "how": "правило: адрес"},
    {"field": "организация", "value": "ООО «Управляющая компания»", "page": 1,
     "line": 3, "how": "правило: организация"},
]
DEMO_CALC = {"volume": 5.0, "tariff": 100.0,
             "utilities_total": 500.0, "additional_total": 50.0, "total": 550.0}


def test_three_templates_present():
    templates = docgen.load_templates()
    ids = {item["id"] for item in templates}
    assert {"inspection_act", "order", "response"} <= ids
    for item in templates:
        assert item["title"] and item["fields"] and item["paragraphs"]


def test_prefill_uses_document_and_calculation():
    template = docgen.load_template("inspection_act")
    fields = docgen.prefill_fields(template, DEMO_FIELDS, DEMO_CALC,
                                   number="АО-2026-001", date_text="17.12.2026")
    by_key = {item["key"]: item for item in fields}
    assert by_key["address"]["value"] == "ул. Ленина, 12"
    assert by_key["number"]["value"] == "АО-2026-001"
    assert by_key["total"]["value"] == "550,00"
    assert by_key["basis"]["filled"] is False
    assert "стр. 1, строка 2" in by_key["address"]["source"]


def test_generate_docx_pdf_and_journal(tmp_path):
    journal = tmp_path / "documents.json"
    result = docgen.generate("inspection_act", DEMO_FIELDS, DEMO_CALC,
                             journal_path=journal, today=date(2026, 12, 17))
    assert result["number"] == "АО-2026-001"
    assert result["date"] == "17.12.2026"
    assert result["docx_bytes"][:2] == b"PK"
    assert result["pdf_bytes"][:4] == b"%PDF"

    document = Document(io.BytesIO(result["docx_bytes"]))
    docx_text = "\n".join(paragraph.text for paragraph in document.paragraphs)
    assert "АКТ осмотра" in docx_text
    assert "ул. Ленина, 12" in docx_text
    assert "[не заполнено]" in docx_text

    pdf = pymupdf.open(stream=result["pdf_bytes"], filetype="pdf")
    pdf_text = "\n".join(page.get_text() for page in pdf)
    pdf.close()
    assert "АКТ осмотра" in pdf_text
    assert "ул. Ленина, 12" in pdf_text

    entries = docgen.read_journal(journal)
    assert entries[-1]["number"] == "АО-2026-001"
    assert "ул. Ленина, 12" not in journal.read_text(encoding="utf-8")

    second = docgen.generate("inspection_act", [], {},
                             journal_path=journal, today=date(2026, 12, 17))
    assert second["number"] == "АО-2026-002"


def test_constructor_page_collects_from_parsed_document(monkeypatch, tmp_path):
    from pathlib import Path

    from streamlit.testing.v1 import AppTest

    journal = tmp_path / "documents.json"
    monkeypatch.setattr(docgen, "default_journal_path", lambda: journal)
    test = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"),
                             default_timeout=180)
    test.query_params["page"] = "claim"
    test.session_state["last_document"] = {
        "name": "demo.pdf", "type": "акт", "fields": DEMO_FIELDS}
    test.session_state["last_calculation"] = DEMO_CALC
    test.run()
    assert not test.exception, [str(item) for item in test.exception]
    button = next(item for item in test.button if item.label == "Собрать документ")
    button.click().run()
    assert not test.exception, [str(item) for item in test.exception]
    assert any("Документ собран" in item.value for item in test.success)
    assert journal.exists()
    assert docgen.read_journal(journal)[-1]["template"] == "inspection_act"


def test_missing_fields_are_marked_in_documents(tmp_path):
    journal = tmp_path / "documents.json"
    result = docgen.generate("order", [], {}, journal_path=journal,
                             today=date(2026, 12, 17))
    assert "Основание" in result["missing"]
    document = Document(io.BytesIO(result["docx_bytes"]))
    assert "[не заполнено]" in "\n".join(p.text for p in document.paragraphs)
    pdf = pymupdf.open(stream=result["pdf_bytes"], filetype="pdf")
    text = "\n".join(page.get_text() for page in pdf)
    pdf.close()
    assert "[не заполнено]" in text
