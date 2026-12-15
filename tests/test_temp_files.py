# -*- coding: utf-8 -*-
"""Временные файлы: после работы не остаётся копий документа."""
import os
from pathlib import Path

import recognition


def test_orientation_temp_file_is_removed(monkeypatch):
    seen = {}

    def fake_angle(path):
        seen["path"] = path
        seen["existed"] = os.path.exists(path)
        seen["payload"] = Path(path).read_bytes()
        return 90

    monkeypatch.setattr(recognition, "orientation_angle", fake_angle)
    payload = b"\x89PNG\r\n\x1a\n" + b"test-image"
    angle = recognition.orientation_angle_image(payload)

    assert angle == 90
    assert seen["existed"] is True
    assert seen["payload"] == payload
    assert not os.path.exists(seen["path"])


def test_orientation_temp_file_is_removed_on_error(monkeypatch):
    seen = {}

    def failing_angle(path):
        seen["path"] = path
        raise RuntimeError("нет движка")

    monkeypatch.setattr(recognition, "orientation_angle", failing_angle)
    angle = recognition.orientation_angle_image(b"not-a-real-image")

    assert angle == 0
    assert "path" in seen
    assert not os.path.exists(seen["path"])
