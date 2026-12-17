# -*- coding: utf-8 -*-
"""Деградация без Ollama и Tesseract: приложение и чтение файлов не падают."""
from pathlib import Path

from streamlit.testing.v1 import AppTest

import core
import document_io
import recognition

ROOT = Path(__file__).resolve().parents[1]


class FakeUpload:
    def __init__(self, name, data):
        self.name = name
        self.data = data

    def getvalue(self):
        return self.data


def test_document_image_without_tesseract(monkeypatch, tmp_path):
    monkeypatch.setattr(document_io.recognition, "tesseract_path", lambda: None)
    monkeypatch.setattr(document_io.settings, "temp_dir", lambda: str(tmp_path))
    image = b"\x89PNG\r\n\x1a\n" + b"picture-bytes"
    pages, _name, needs_ocr, path = document_io.read_document(FakeUpload("photo.png", image))
    try:
        assert pages == [{"page": 1, "text": ""}]
        assert needs_ocr is True
    finally:
        document_io.drop_temp(path)
    assert list(tmp_path.iterdir()) == []


def test_app_page_document_without_ollama_and_tesseract(monkeypatch):
    monkeypatch.setattr(recognition, "tesseract_path", lambda: None)
    monkeypatch.setattr(core, "engine_live", lambda *args, **kwargs: False)
    test = AppTest.from_file(str(ROOT / "app.py"), default_timeout=180)
    test.query_params["page"] = "doc"
    test.run()
    assert not test.exception, [str(item) for item in test.exception]


def test_demo_mode_uses_corpus_and_shows_trace(monkeypatch):
    monkeypatch.setenv("NEURO_DEMO", "1")
    test = AppTest.from_file(str(ROOT / "app.py"), default_timeout=180)
    test.query_params["page"] = "doc"
    test.run()
    assert not test.exception, [str(item) for item in test.exception]
    assert any(item.label == "Демо-документ" for item in test.selectbox)
    labels = [getattr(item, "label", "") for item in test.expander]
    assert any("Трассировка" in label for label in labels)
    assert any("Черновик. Требует проверки сотрудником" in caption.value
               for caption in test.caption)
    assert test.session_state["last_document"]["fields"]
