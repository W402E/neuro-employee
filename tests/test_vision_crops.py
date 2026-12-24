# -*- coding: utf-8 -*-
"""Кэш замеров по вырезам не смешивает модели и промпты."""
import json

from PIL import Image

import vision
from tools import vision_crops as crops


def test_vlm_cache_respects_model_prompt_and_context(tmp_path, monkeypatch):
    crop = tmp_path / "crop.png"
    crop.write_bytes(b"crop")
    calls = []

    def fake_read(payload, kind=None, prompt=None, context=None, use_cache=True,
                  num_predict=None):
        calls.append((prompt, context))
        return {"status": "ok", "text": "1", "model": "model-a",
                "cached": False, "error": None}

    monkeypatch.setattr(crops.settings, "vision_model", lambda: "model-a")
    monkeypatch.setattr(crops.vision, "read_crop", fake_read)
    cache = tmp_path / "cache.json"
    first = crops._read_vlm(crop, cache, False, "prompt-1")
    second = crops._read_vlm(crop, cache, False, "prompt-1")
    assert first["text"] == "1"
    assert second["text"] == "1"
    assert first["context_warning"] == vision.CONTEXT_WARNING
    assert second["context_warning"] == vision.CONTEXT_WARNING
    assert calls == [("prompt-1", None)]
    third = crops._read_vlm(crop, cache, False, "prompt-2")
    assert third["prompt"] == "prompt-2"
    assert calls == [("prompt-1", None), ("prompt-2", None)]
    assert json.loads(cache.read_text(encoding="utf-8"))["prompt"] == "prompt-2"

    calls.clear()
    monkeypatch.setattr(crops.settings, "vision_model", lambda: "model-b")
    crops._read_vlm(crop, cache, False, "prompt-2")
    assert calls == [("prompt-2", None)]

    monkeypatch.setattr(crops.settings, "vision_model", lambda: "model-a")
    context = {"meaning": "контекст листка"}
    calls.clear()
    with_context = crops._read_vlm(crop, cache, False, "prompt-2", context)
    crops._read_vlm(crop, cache, False, "prompt-2", context)
    assert calls == [("prompt-2", context)]
    assert with_context["context_warning"] is None


def test_vlm_cache_respects_num_predict(tmp_path, monkeypatch):
    crop = tmp_path / "crop.png"
    crop.write_bytes(b"crop")
    calls = []

    def fake_read(payload, kind=None, prompt=None, context=None, use_cache=True,
                  num_predict=None):
        calls.append(num_predict)
        return {"status": "ok", "text": "1", "model": "model-a",
                "cached": False, "error": None}

    monkeypatch.setattr(crops.settings, "vision_model", lambda: "model-a")
    monkeypatch.setattr(crops.vision, "read_crop", fake_read)
    cache = tmp_path / "cache.json"
    crops._read_vlm(crop, cache, False, "prompt", num_predict=512)
    crops._read_vlm(crop, cache, False, "prompt", num_predict=512)
    crops._read_vlm(crop, cache, False, "prompt", num_predict=1024)
    assert calls == [512, 1024]


def test_make_crops_uses_explicit_output_and_reference_shape(tmp_path):
    source = Image.new("RGB", (100, 60), "white")
    rows = [{"rect": {"x": 0.1, "y": 0.1, "w": 0.2, "h": 0.2},
             "orientation": 0}]
    result = crops.make_crops(rows, {0: source}, "demo", 0.12, tmp_path)
    assert len(result) == 1
    assert result[0]["row"] == 1
    assert result[0]["size"][0] > 0 and result[0]["size"][1] > 0
    assert (tmp_path / "crops_demo" / "row_01.png").exists()


def test_sheet_context_uses_only_text_from_sheet():
    rows = [
        {"value": "Дневник самоконтроля артериального давления."},
        {"value": "120/80"},
        {"value": "АД"},
        {"value": "АД"},
    ]
    context = crops.sheet_context(rows)
    assert "Дневник самоконтроля артериального давления." in context
    assert "АД" in context
    assert "120/80" not in context
    assert "«/» — разделитель" in context
    assert "случайная помарка" in context
