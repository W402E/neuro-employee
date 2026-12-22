# -*- coding: utf-8 -*-
"""Кэш замеров по вырезам не смешивает модели и промпты."""
import json

from tools import vision_crops as crops


def test_vlm_cache_respects_model_and_prompt(tmp_path, monkeypatch):
    crop = tmp_path / "crop.png"
    crop.write_bytes(b"crop")
    calls = []

    def fake_read(payload, kind=None, prompt=None, use_cache=True):
        calls.append(prompt)
        return {"status": "ok", "text": "1", "model": "model-a",
                "cached": False, "error": None}

    monkeypatch.setattr(crops.settings, "vision_model", lambda: "model-a")
    monkeypatch.setattr(crops.vision, "read_crop", fake_read)
    cache = tmp_path / "cache.json"
    first = crops._read_vlm(crop, cache, False, "prompt-1")
    second = crops._read_vlm(crop, cache, False, "prompt-1")
    assert first["text"] == "1"
    assert second["text"] == "1"
    assert calls == ["prompt-1"]
    third = crops._read_vlm(crop, cache, False, "prompt-2")
    assert third["prompt"] == "prompt-2"
    assert calls == ["prompt-1", "prompt-2"]
    assert json.loads(cache.read_text(encoding="utf-8"))["prompt"] == "prompt-2"

    calls.clear()
    monkeypatch.setattr(crops.settings, "vision_model", lambda: "model-b")
    crops._read_vlm(crop, cache, False, "prompt-2")
    assert calls == ["prompt-2"]
