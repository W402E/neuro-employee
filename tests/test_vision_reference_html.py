# -*- coding: utf-8 -*-
"""Визуальная HTML-форма эталона v6: один уголок, поворот, JSON/CSV, без внешних ссылок."""
import base64
import io
import re
import shutil
import subprocess
from pathlib import Path

import pytest
from PIL import Image

from tools.build_vision_reference_html import (
    build,
    image_data_uri,
    image_payload,
    photo_files,
    rect_from_display,
    rect_to_display,
)


def _synthetic(path, size=(40, 20)):
    Image.new("RGB", size, "white").save(path)
    return path


def test_photo_files_map_like_stage0(tmp_path):
    folder = tmp_path / "photos"
    folder.mkdir()
    for index in range(6):
        _synthetic(folder / ("%02d.jpg" % (index + 1)))
    found = photo_files(folder, numbers=(2, 6))
    assert [name for name, _ in found] == ["photo_02", "photo_06"]
    assert found[0][1].name == "02.jpg"
    assert found[1][1].name == "06.jpg"


def test_html_form_is_local_and_starts_empty(tmp_path):
    photo = _synthetic(tmp_path / "tiny.jpg")
    target = tmp_path / "vision-reference-form.html"
    build(target, photos=[("photo_02", photo)])
    text = target.read_text(encoding="utf-8")
    assert "data:image/jpeg;base64," in text
    assert "http://" not in text and "https://" not in text
    assert text.count('class="field"') == 0
    assert 'class="rotate"' in text
    assert 'data-dir="1"' in text and 'data-dir="-1"' in text
    assert 'class="overlay"' in text
    assert 'class="draft-frame"' in text and 'data-handle' in text
    assert "✥" not in text and "move-handle" not in text
    assert 'data-handle="move"' in text
    assert "+ поле" in text and "+ строка" in text
    assert "Удалить" in text
    assert text.count('class="save-sheet"') == 1
    assert text.count('class="finish-sheet"') == 1
    assert text.count('class="fix-sheet"') == 1
    assert "Загрузить прогресс" in text
    assert "Лист завершён" in text and "Исправить" in text
    assert "localStorage" in text and "beforeunload" in text
    assert "vision-reference-progress.json" in text
    assert "vision-reference-done-" in text
    assert "save-sheet" in text and "save-state" in text and "notice" in text
    assert "Сохранить JSON" in text and "Скачать CSV" in text
    assert "vision-reference-filled.json" in text
    assert "vision-reference-filled.csv" in text
    assert "rect" in text and "orientation" in text
    assert 'data-orientation="0"' in text
    assert "Ответы VLM и Tesseract здесь не показываются" in text
    assert "«не видно»" in text
    assert "ПДн не вписывайте" in text
    assert "vision-stage0" not in text and "round1" not in text


def test_v6_floating_panel_controls(tmp_path):
    photo = _synthetic(tmp_path / "tiny.jpg")
    target = tmp_path / "form.html"
    build(target, photos=[("photo_02", photo)])
    text = target.read_text(encoding="utf-8")
    assert text.count('class="annot-panel"') == 1
    assert text.count('class="panel-value"') == 1
    assert text.count('class="panel-add"') == 1
    assert text.count('class="panel-undo"') == 1
    assert text.count('class="panel-recent"') == 1
    assert "Панель разметки" in text
    assert "Поле" in text and "Значение" in text and "Примечание" in text
    assert "+ Добавить строку" in text
    assert "Следующая строка" in text
    assert "Отменить последнюю" in text
    assert "Две последние строки" in text
    assert "function panelAdd" in text
    assert "function panelUndo" in text
    assert "function updatePanel" in text
    assert "panel: panelValues(section)" in text
    assert "const panel = state.panel || {}" in text
    assert "Две последние строки" in text


def test_v6_enter_adds_and_no_move_handle(tmp_path):
    photo = _synthetic(tmp_path / "tiny.jpg")
    target = tmp_path / "form.html"
    build(target, photos=[("photo_02", photo)])
    text = target.read_text(encoding="utf-8")
    assert "✥" not in text
    assert "move-handle" not in text
    assert 'data-handle="move"' in text
    assert "stroke-width: 1.5" in text
    assert "за саму область" in text
    assert "Enter в поле «Значение»" in text
    assert "document.addEventListener('keydown'" in text
    assert "event.key !== 'Enter'" in text
    assert "event.isComposing" in text
    assert "event.target.closest('input.panel-value')" in text
    assert "panelAdd(section)" in text
    assert "version: 6" in text


def test_v6_one_small_bottom_right_corner(tmp_path):
    photo = _synthetic(tmp_path / "tiny.jpg")
    target = tmp_path / "form.html"
    build(target, photos=[("photo_02", photo)])
    text = target.read_text(encoding="utf-8")
    assert text.count("markup += handleMarkup(") == 1
    assert "handleMarkup(x + w, y + h, 'se')" in text
    for name in ("nw", "ne", "sw"):
        assert "handleMarkup(x, y, '%s')" % name not in text
        assert 'data-handle="%s"' % name not in text
    assert "const HANDLE_RADIUS = 4;" in text
    assert "const HANDLE_HIT_RADIUS = 7;" in text
    assert 'fill-opacity="0.85"' in text
    assert "маленьким уголком справа внизу" in text
    assert "один маленький уголок справа внизу" in text


def test_v3_save_restore_and_finish_handlers(tmp_path):
    photo = _synthetic(tmp_path / "tiny.jpg")
    target = tmp_path / "form.html"
    build(target, photos=[("photo_02", photo)])
    text = target.read_text(encoding="utf-8")
    assert "localStorage.setItem" in text
    assert "localStorage.getItem" in text
    assert "beforeunload" in text
    assert "scheduleAutosave" in text
    assert "saveSheet" in text
    assert "finishSheet" in text
    assert "fixSheet" in text
    assert "loadProgressFile" in text
    assert "status: 'done'" in text
    assert "date: date" in text
    assert "vision-reference-done-" in text
    assert "vision-reference-progress.json" in text
    assert "Восстановлено из сохранения" in text
    assert "Исправить" in text


def test_html_form_can_render_initial_rows(tmp_path):
    photo = _synthetic(tmp_path / "tiny.jpg")
    target = tmp_path / "form.html"
    build(target, photos=[("photo_02", photo)], rows_per_photo=3)
    text = target.read_text(encoding="utf-8")
    assert text.count('class="field"') == 3
    assert text.count("data-rect=") == 3


def test_html_images_are_data_uris(tmp_path):
    photo = _synthetic(tmp_path / "tiny.jpg")
    target = tmp_path / "form.html"
    build(target, photos=[("photo_02", photo)])
    text = target.read_text(encoding="utf-8")
    sources = re.findall(r'<img src="([^"]+)"', text)
    assert len(sources) == 1
    assert sources[0].startswith("data:image/jpeg;base64,")


def test_image_is_resized_without_upscale(tmp_path):
    large = _synthetic(tmp_path / "large.jpg", size=(2000, 700))
    payload = image_payload(large, max_width=1400)
    assert payload["width"] == 1400
    assert payload["height"] < 700
    uri = image_data_uri(large, max_width=1400)
    decoded = base64.b64decode(uri.split(",", 1)[1])
    with Image.open(io.BytesIO(decoded)) as image:
        assert image.width == 1400
        assert image.width < 2000
    small = _synthetic(tmp_path / "small.jpg", size=(40, 20))
    payload = image_payload(small, max_width=1400)
    assert payload["width"] == 40 and payload["height"] == 20


def test_rotation_geometry_roundtrip():
    rect = {"x": 0.1, "y": 0.2, "w": 0.3, "h": 0.4}
    assert rect_to_display(rect, 0) == rect
    assert rect_to_display(rect, 90) == {"x": 0.2, "y": 0.6, "w": 0.4, "h": 0.3}
    assert rect_to_display(rect, 180) == pytest.approx(
        {"x": 0.6, "y": 0.4, "w": 0.3, "h": 0.4})
    assert rect_to_display(rect, 270) == {
        "x": pytest.approx(0.4), "y": pytest.approx(0.1),
        "w": pytest.approx(0.4), "h": pytest.approx(0.3)}
    for angle in (0, 90, 180, 270):
        display = rect_to_display(rect, angle)
        assert all(0 <= display[key] <= 1 for key in ("x", "y", "w", "h"))
        back = rect_from_display(display, angle)
        assert back == pytest.approx(rect)
    full = {"x": 0, "y": 0, "w": 1, "h": 1}
    assert rect_to_display(full, 90) == full
    assert rect_from_display(full, 270) == full


def test_generated_javascript_parses(tmp_path):
    node = shutil.which("node")
    if not node:
        pytest.skip("Node не установлен")
    photo = _synthetic(tmp_path / "tiny.jpg")
    target = tmp_path / "form.html"
    build(target, photos=[("photo_02", photo)])
    match = re.search(r"<script>(.*)</script>", target.read_text(encoding="utf-8"),
                      flags=re.S)
    assert match
    script = tmp_path / "form.js"
    script.write_text(match.group(1), encoding="utf-8")
    result = subprocess.run([node, "--check", str(script)], capture_output=True,
                            text=True, encoding="utf-8", errors="replace")
    assert result.returncode == 0, result.stderr


def test_generator_does_not_import_vision_or_tesseract():
    source = (Path(__file__).resolve().parents[1] / "tools"
              / "build_vision_reference_html.py").read_text(encoding="utf-8")
    assert "import vision" not in source
    assert "read_crop" not in source
    assert "pytesseract" not in source
