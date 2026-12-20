# -*- coding: utf-8 -*-
"""Видящий модуль: настройки, кэш, таймауты и детерминированная сверка чисел."""
from decimal import Decimal

import pytest

import vision


class FakeLogger:
    def __init__(self):
        self.messages = []

    def info(self, message, *args):
        self.messages.append(message % args)


@pytest.fixture(autouse=True)
def reset_vision():
    vision._reset_state()
    vision.clear_cache()
    yield
    vision._reset_state()
    vision.clear_cache()


def fake_response(text):
    return {"message": {"content": text}}


def test_parse_number_accepts_russian_formats():
    assert vision.parse_number("3 200,40") == Decimal("3200.40")
    assert vision.parse_number("2 494,71 ₽") == Decimal("2494.71")
    assert vision.parse_number("3200.40") == Decimal("3200.40")
    assert vision.parse_number("3,200.40") == Decimal("3200.40")
    assert vision.parse_number("") is None


def test_arithmetic_confirmed_and_not_confirmed():
    good = vision.check_arithmetic("10", "320,04", "3 200,40")
    assert good["label"] == "подтверждено"
    assert good["difference"] == "0.00"
    bad = vision.check_arithmetic("10", "320,04", "3 000,00")
    assert bad["label"] == "нужна проверка"
    missing = vision.check_arithmetic("10", "", "3 200,40")
    assert missing["label"] == "нужна проверка"


def test_cross_check_needs_two_sources():
    alone = vision.cross_check(tesseract="3200,40")
    assert alone["label"] == "нужна проверка"
    assert alone["missing"] == ["vision", "arithmetic"]


def test_cross_check_confirms_two_equal_sources_and_three():
    two = vision.cross_check(tesseract="3200,40", vision="3 200.40")
    assert two["label"] == "подтверждено"
    three = vision.cross_check(tesseract="3200,40", vision="3200.40",
                               arithmetic="3200.40")
    assert three["label"] == "подтверждено"


def test_cross_check_marks_disagreement():
    result = vision.cross_check(tesseract="3200,40", vision="3200,00",
                                arithmetic="3200.40")
    assert result["label"] == "нужна проверка"
    assert result["reason"] == "есть расхождение"


def test_read_crop_disabled_without_network(monkeypatch):
    monkeypatch.setattr(vision, "is_enabled", lambda: False)
    monkeypatch.setattr(vision, "_engine_live", lambda: True)
    called = []
    monkeypatch.setattr(vision, "_post_chat",
                        lambda payload, timeout: called.append(1) or fake_response(""))
    result = vision.read_crop(b"image")
    assert result["status"] == "disabled"
    assert result["error"] == "disabled"
    assert called == []


def test_read_crop_unavailable_without_ollama(monkeypatch):
    monkeypatch.setattr(vision, "is_enabled", lambda: True)
    monkeypatch.setattr(vision, "_engine_live", lambda: False)
    called = []
    monkeypatch.setattr(vision, "_post_chat",
                        lambda payload, timeout: called.append(1) or fake_response(""))
    result = vision.read_crop(b"image")
    assert result["status"] == "unavailable"
    assert called == []


def test_read_crop_sends_one_image_and_caches(monkeypatch):
    monkeypatch.setattr(vision, "is_enabled", lambda: True)
    monkeypatch.setattr(vision, "_engine_live", lambda: True)
    monkeypatch.setattr(vision.settings, "vision_model", lambda: "test-vision")
    calls = []
    payloads = []

    def fake_post(payload, timeout):
        calls.append(timeout)
        payloads.append(payload)
        return fake_response("3200,40")

    monkeypatch.setattr(vision, "_post_chat", fake_post)
    first = vision.read_crop(b"crop-bytes", kind="total", prompt="test")
    second = vision.read_crop(b"crop-bytes", kind="total", prompt="test")
    assert first["status"] == "ok"
    assert first["text"] == "3200,40"
    assert first["cached"] is False and second["cached"] is True
    assert len(calls) == 1
    message = payloads[0]["messages"][0]
    assert len(message["images"]) == 1
    assert payloads[0]["options"]["temperature"] == 0
    assert payloads[0]["keep_alive"] == "10m"


def test_timeouts_are_cold_then_warm(monkeypatch):
    monkeypatch.setattr(vision, "is_enabled", lambda: True)
    monkeypatch.setattr(vision, "_engine_live", lambda: True)
    timeouts = []
    monkeypatch.setattr(vision, "_post_chat",
                        lambda payload, timeout: timeouts.append(timeout) or fake_response("1"))
    vision.read_crop(b"first", use_cache=False)
    vision.read_crop(b"second", use_cache=False)
    assert timeouts == [180, 90]


def test_timeout_is_returned_as_error(monkeypatch):
    monkeypatch.setattr(vision, "is_enabled", lambda: True)
    monkeypatch.setattr(vision, "_engine_live", lambda: True)

    def boom(payload, timeout):
        raise TimeoutError("too slow")

    monkeypatch.setattr(vision, "_post_chat", boom)
    result = vision.read_crop(b"image")
    assert result["status"] == "error"
    assert result["error"] == "timeout"


def test_log_has_no_model_text(monkeypatch):
    monkeypatch.setattr(vision, "is_enabled", lambda: True)
    monkeypatch.setattr(vision, "_engine_live", lambda: True)
    monkeypatch.setattr(vision, "_post_chat",
                        lambda payload, timeout: fake_response("SECRET-999"))
    logger = FakeLogger()
    monkeypatch.setattr(vision, "LOGGER", logger)
    vision.read_crop(b"image")
    assert logger.messages
    assert all("SECRET-999" not in message for message in logger.messages)


def test_warm_up_loads_model(monkeypatch):
    monkeypatch.setattr(vision, "is_enabled", lambda: True)
    monkeypatch.setattr(vision, "_engine_live", lambda: True)
    captured = []

    def fake_post(payload, timeout):
        captured.append(payload)
        return fake_response("готово")

    monkeypatch.setattr(vision, "_post_chat", fake_post)
    result = vision.warm_up()
    assert result["status"] == "ok"
    assert vision.is_warm() is True
    assert captured[0]["keep_alive"] == "10m"
    assert "images" not in captured[0]["messages"][0]
