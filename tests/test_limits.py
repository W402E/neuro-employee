# -*- coding: utf-8 -*-
"""Лимиты обработки: страницы, DPI рендера, таймаут OCR."""
import limits
import recognition


def test_limits_are_set():
    assert limits.MAX_PAGES == 30
    assert limits.MAX_RENDER_DPI == 300
    assert limits.OCR_TIMEOUT_SECONDS == 120
    assert limits.TARGET_PIXELS == 3508


def test_render_factor_respects_dpi_limit():
    assert limits.render_factor(1000) <= limits.MAX_RENDER_DPI / 72.0 + 1e-9
    assert limits.render_factor(10000) <= limits.TARGET_PIXELS / 10000 + 1e-9
    assert limits.render_factor(0) > 0


def test_page_ocr_timeout_stops_rotations(monkeypatch):
    calls = []

    def fake_ocr(path, page, pixels, mode, angle, timeout=120):
        calls.append(angle)
        return ""

    monkeypatch.setattr(recognition, "_ocr_once", fake_ocr)
    monkeypatch.setattr(recognition.limits, "OCR_TIMEOUT_SECONDS", 0)
    text, angle = recognition.read_page_best("dummy.pdf", 1)
    assert text == ""
    assert angle == 0
    assert calls == []
