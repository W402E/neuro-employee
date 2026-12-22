# -*- coding: utf-8 -*-
"""Локальная страница кандидатов: вырезы, сырые ответы, пометки, без внешних ссылок."""
import json
import re
import shutil
import subprocess

import pytest
from PIL import Image

from tools.build_vision_crop_candidates_page import (
    build,
    candidate_rows,
    crop_box,
    rect_to_display,
)


def _photo(path, size=(240, 160)):
    Image.new("RGB", size, "white").save(path)
    return path


def _reference(path, rows):
    data = []
    for index in range(1, rows + 1):
        data.append({
            "photo": "photo_06",
            "field": "Поле-%d" % index,
            "value": "12,00" if index == 2 else "не видно",
            "rect": {"x": 0.1, "y": 0.2, "w": 0.3, "h": 0.2},
            "orientation": 90,
            "note": "",
            "status": "done",
            "date": "2026-12-21T00:00:00Z",
        })
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return data


def _raw(path, text, status="ok", model="qwen2.5vl:3b"):
    path.write_text(json.dumps({
        "status": status, "text": text, "model": model,
        "seconds": 1.0, "cached": False, "error": None,
    }, ensure_ascii=False), encoding="utf-8")


def test_candidate_groups_read_summary_rows(tmp_path):
    summary = tmp_path / "summary_margin.json"
    summary.write_text(json.dumps({
        "questions": {"vlm_no_overlap": [2, 4]},
        "row_records": [
            {"row": 2, "expected_count": 2, "vlm": {"matched": 0}},
            {"row": 3, "expected_count": 2, "vlm": {"matched": 1}},
            {"row": 4, "expected_count": 2, "vlm": {"matched": 0}},
        ],
    }), encoding="utf-8")
    assert candidate_rows(summary_path=summary) == [(2, "strong"), (4, "strong"),
                                                      (3, "partial")]


def test_page_is_local_and_shows_missing_raw_answers(tmp_path):
    photo = _photo(tmp_path / "photo.jpg")
    reference = tmp_path / "reference.json"
    _reference(reference, 4)
    run_dir = tmp_path / "run"
    run_dir.mkdir()
    _raw(run_dir / "vlm_margin_row_02.json", "56,78")
    _raw(run_dir / "tess_margin_row_02.json", "56 78")
    _raw(run_dir / "tess_digits_margin_row_02.json", "5678")
    before = reference.read_bytes()
    target = tmp_path / "кандидаты.html"
    build(output=target, reference=reference, photo=photo, run_dir=run_dir,
          summary=tmp_path / "нет.json", strong=[2], partial=[3])
    text = target.read_text(encoding="utf-8")
    assert reference.read_bytes() == before
    assert "http://" not in text and "https://" not in text
    assert text.count("data:image/png;base64,") == 2
    assert "Строка 2" in text and "Строка 3" in text
    assert "сильный кандидат" in text and "частичное чтение" in text
    assert "Поле-2" in text and "12,00" in text
    assert "56,78" in text and "56 78" in text and "5678" in text
    assert text.count("нет сохранённого ответа") >= 1
    assert "Tesseract PSM 6" in text and "Tesseract цифры (PSM 7)" in text
    assert "qwen2.5vl:3b" in text
    assert "✥" not in text and "move-handle" not in text
    assert "Сохранить JSON" in text
    assert "vision-crop-candidates-review.json" in text
    assert "document.addEventListener('keydown'" in text
    assert "event.key !== 'Enter'" in text
    assert "event.target.closest('input.correct-value')" in text
    assert "setVerdict(card, 'error')" in text
    assert re.search(r"Эталон\s+автоматически\s+не правится", text)


def test_page_javascript_parses(tmp_path):
    node = shutil.which("node")
    if not node:
        pytest.skip("Node не установлен")
    photo = _photo(tmp_path / "photo.jpg")
    reference = tmp_path / "reference.json"
    _reference(reference, 2)
    target = tmp_path / "candidates.html"
    build(output=target, reference=reference, photo=photo,
          run_dir=tmp_path / "нет-run", summary=tmp_path / "нет.json",
          strong=[2], partial=[])
    match = re.search(r"<script>(.*)</script>", target.read_text(encoding="utf-8"),
                      flags=re.S)
    assert match
    script = tmp_path / "candidates.js"
    script.write_text(match.group(1), encoding="utf-8")
    result = subprocess.run([node, "--check", str(script)], capture_output=True,
                            text=True, encoding="utf-8", errors="replace")
    assert result.returncode == 0, result.stderr


def test_crop_geometry_uses_orientation_and_margin():
    row = {"rect": {"x": 0.1, "y": 0.2, "w": 0.3, "h": 0.2}, "orientation": 90}
    display = rect_to_display(row["rect"], 90)
    assert display == pytest.approx({"x": 0.2, "y": 0.6, "w": 0.2, "h": 0.3})
    box = crop_box(row["rect"], 90, 100, 200, margin=0.12)
    assert box == (12, 112, 48, 188)


def test_builder_does_not_call_models():
    from pathlib import Path
    source = (Path(__file__).resolve().parents[1] / "tools"
              / "build_vision_crop_candidates_page.py").read_text(encoding="utf-8")
    assert "import vision" not in source
    assert "read_crop" not in source
    assert "read_page" not in source
    assert "read_digits" not in source
