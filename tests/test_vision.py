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


def test_cross_check_needs_three_sources():
    alone = vision.cross_check(tesseract="3200,40")
    assert alone["label"] == "нужна проверка"
    assert alone["missing"] == ["vision", "arithmetic"]
    two = vision.cross_check(tesseract="3200,40", vision="3 200.40")
    assert two["label"] == "нужна проверка"
    assert two["missing"] == ["arithmetic"]


def test_cross_check_confirms_only_three_equal_sources():
    three = vision.cross_check(tesseract="3200,40", vision="3200.40",
                               arithmetic="3200.40")
    assert three["label"] == "подтверждено"
    assert three["missing"] == []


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


def test_cache_respects_output_limit(monkeypatch):
    monkeypatch.setattr(vision, "is_enabled", lambda: True)
    monkeypatch.setattr(vision, "_engine_live", lambda: True)
    calls = []
    monkeypatch.setattr(vision, "_post_chat",
                        lambda payload, timeout: calls.append(1) or fake_response("1"))
    first = vision.read_crop(b"cache-limit", num_predict=512)
    second = vision.read_crop(b"cache-limit", num_predict=512)
    third = vision.read_crop(b"cache-limit", num_predict=1024)
    assert first["cached"] is False
    assert second["cached"] is True
    assert third["cached"] is False
    assert len(calls) == 2


def test_read_crop_accepts_page_limits(monkeypatch):
    monkeypatch.setattr(vision, "is_enabled", lambda: True)
    monkeypatch.setattr(vision, "_engine_live", lambda: True)
    payloads = []
    timeouts = []

    def fake_post(payload, timeout):
        payloads.append(payload)
        timeouts.append(timeout)
        return fake_response("готово")

    monkeypatch.setattr(vision, "_post_chat", fake_post)
    result = vision.read_crop(b"page", prompt="page", use_cache=False,
                              num_predict=512, timeout=300)
    assert result["status"] == "ok"
    assert payloads[0]["options"]["num_predict"] == 512
    assert timeouts == [300]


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


def test_context_is_added_to_prompt(monkeypatch):
    monkeypatch.setattr(vision, "is_enabled", lambda: True)
    monkeypatch.setattr(vision, "_engine_live", lambda: True)
    captured = []

    def fake_post(payload, timeout):
        captured.append(payload)
        return fake_response("100")

    monkeypatch.setattr(vision, "_post_chat", fake_post)
    context = {"document_type": "квитанция", "field": "показание",
               "source": "строка таблицы", "character_type": "цифры",
               "meaning": "смысл листка"}
    first = vision.read_crop(b"context-a", context=context, use_cache=False)
    second = vision.read_crop(b"context-a",
                              context={"document_type": "квитанция",
                                       "field": "сумма"}, use_cache=False)
    assert first["status"] == "ok"
    assert second["status"] == "ok"
    assert "вид документа — квитанция" in captured[0]["messages"][0]["content"]
    assert "поле — показание" in captured[0]["messages"][0]["content"]
    assert "о чём документ — смысл листка" in captured[0]["messages"][0]["content"]
    assert first["context_warning"] is None
    assert second["context_warning"] == vision.CONTEXT_WARNING
    assert len(captured) == 2


def test_context_warning_requires_meaning():
    assert vision.context_warning(None) == vision.CONTEXT_WARNING
    assert vision.context_warning({}) == vision.CONTEXT_WARNING
    assert vision.context_warning({"document_type": "квитанция"}) == vision.CONTEXT_WARNING
    assert vision.context_warning({"meaning": "  "}) == vision.CONTEXT_WARNING
    assert vision.context_warning({"meaning": "смысл листка"}) == ""


def test_read_crop_warns_without_context(monkeypatch):
    monkeypatch.setattr(vision, "is_enabled", lambda: True)
    monkeypatch.setattr(vision, "_engine_live", lambda: True)
    captured = []

    def fake_post(payload, timeout):
        captured.append(payload)
        return fake_response("100")

    monkeypatch.setattr(vision, "_post_chat", fake_post)
    result = vision.read_crop(b"no-context", use_cache=False)
    assert result["status"] == "ok"
    assert result["context_warning"] == vision.CONTEXT_WARNING
    assert vision.CONTEXT_WARNING not in captured[0]["messages"][0]["content"]


def test_read_variants_passes_context_to_crop(monkeypatch):
    captured = []

    def fake_crop(image_bytes, kind="digits", prompt=None, context=None,
                  use_cache=True):
        captured.append(context)
        return {"status": "ok", "text": '{"variants": [{"value": "12"}]}',
                "crop_hash": "a" * 64, "kind": kind, "seconds": 0.1,
                "cached": False, "model": "test", "crop_id": "a" * 12,
                "error": None,
                "context_warning": vision.context_warning(context) or None}

    monkeypatch.setattr(vision, "read_crop", fake_crop)
    result = vision.read_variants(b"image", context={"meaning": "смысл листка"})
    assert captured == [{"meaning": "смысл листка"}]
    assert result["context_warning"] is None


def test_parse_variants_keeps_model_probabilities_honest():
    parsed = vision.parse_variants(
        '{"variants": [{"value": "3200,40", "probability": 0.7}, '
        '{"value": "3200,00", "probability": null}]}')
    assert len(parsed) == 2
    assert parsed[0]["probability"] == 0.7
    assert parsed[0]["probability_source"] == "model"
    assert parsed[1]["probability"] is None
    assert parsed[1]["probability_source"] == "not_model"


def test_read_variants_uses_one_call_and_note(monkeypatch):
    def fake_crop(image_bytes, kind="digits", prompt=None, context=None,
                  use_cache=True):
        return {"status": "ok", "text": '{"variants": [{"value": "12"}]}',
                "crop_hash": "a" * 64, "kind": kind, "seconds": 0.1,
                "cached": False, "model": "test", "crop_id": "a" * 12,
                "error": None}

    monkeypatch.setattr(vision, "read_crop", fake_crop)
    result = vision.read_variants(b"image")
    assert result["status"] == "ok"
    assert result["variants"][0]["value"] == "12"
    assert result["probability_note"] == "вероятность не от модели"


def test_journal_reference_and_autofill(tmp_path):
    path = tmp_path / "journal.jsonl"
    crop_hash = "b" * 64
    vision.confirm_reading(crop_hash, document_type="квитанция", field="итог",
                           value="3 200,40", user_label="u1", path=path)
    vision.confirm_reading(crop_hash, document_type="квитанция", field="итог",
                           value="3200.40", user_label="u2", path=path)
    reference = vision.reference_reading(crop_hash, document_type="квитанция",
                                         field="итог", path=path)
    assert reference["status"] == "reference"
    assert reference["label"] == "эталонное прочтение"
    assert reference["value"] == "3 200,40"
    filled = vision.autofill_reference(crop_hash, document_type="квитанция",
                                       field="итог", path=path)
    assert filled["value"] == "3 200,40"


def test_journal_masks_pii_and_does_not_autofill(tmp_path):
    path = tmp_path / "journal.jsonl"
    crop_hash = "c" * 64
    record = vision.confirm_reading(crop_hash, document_type="акт", field="адрес",
                                    value="ул. Тестовая, д. 1", user_label="u1",
                                    path=path)
    assert record["redacted"] is True
    assert "Тестовая" not in record["value"]
    reference = vision.reference_reading(crop_hash, document_type="акт",
                                         field="адрес", path=path)
    assert reference["status"] == "redacted"
    assert reference["value"] is None


def test_review_handwriting_marks_candidates_for_human(monkeypatch):
    def fake_variants(image_bytes, kind="digits", context=None, use_cache=True):
        return {"status": "ok", "crop_hash": "d" * 64, "cached": False,
                "model": "test", "seconds": 0.1,
                "probability_note": "вероятность не от модели",
                "variants": [
                    {"value": "3200,40", "probability": None,
                     "probability_source": "not_model"},
                    {"value": "3200,00", "probability": None,
                     "probability_source": "not_model"},
                ]}

    monkeypatch.setattr(vision, "read_variants", fake_variants)
    result = vision.review_handwriting(b"image", field="итог", volume="10",
                                       tariff="320,04")
    assert result["needs_human"] is True
    assert len(result["candidates"]) == 2
    assert result["candidates"][0]["arithmetic"]["label"] == "подтверждено"
    assert result["candidates"][1]["arithmetic"]["label"] == "нужна проверка"
    assert all(item["label"] == "нужна проверка" for item in result["candidates"])


def test_previous_reading_must_not_be_lower():
    assert vision._previous_for("110", ["100"])["label"] == "подтверждено"
    assert vision._previous_for("90", ["100"])["label"] == "нужна проверка"
