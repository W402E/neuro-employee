# -*- coding: utf-8 -*-
"""Визуальная HTML-форма эталона: фото, строки, JSON/CSV, без внешних ссылок."""
import base64
import io
import re
from pathlib import Path

from PIL import Image

from tools.build_vision_reference_html import build, image_data_uri, photo_files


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


def test_html_form_is_local_and_has_ten_rows(tmp_path):
    photo = _synthetic(tmp_path / "tiny.jpg")
    target = tmp_path / "vision-reference-form.html"
    build(target, photos=[("photo_02", photo)], rows_per_photo=10)
    text = target.read_text(encoding="utf-8")
    assert "data:image/jpeg;base64," in text
    assert "http://" not in text and "https://" not in text
    assert text.count('class="field"') == 10
    assert text.count('class="value"') == 10
    assert text.count('class="note"') == 10
    assert "+ строка" in text
    assert "Сохранить JSON" in text
    assert "Скачать CSV" in text
    assert "vision-reference-filled.json" in text
    assert "vision-reference-filled.csv" in text
    assert "Ответы VLM и Tesseract здесь не показываются" in text
    assert "«не видно»" in text
    assert "ПДн не вписывайте" in text
    assert "vision-stage0" not in text and "round1" not in text


def test_html_images_are_data_uris(tmp_path):
    photo = _synthetic(tmp_path / "tiny.jpg")
    target = tmp_path / "form.html"
    build(target, photos=[("photo_02", photo)], rows_per_photo=10)
    text = target.read_text(encoding="utf-8")
    sources = re.findall(r'<img src="([^"]+)"', text)
    assert len(sources) == 1
    assert sources[0].startswith("data:image/jpeg;base64,")


def test_image_is_resized_without_upscale(tmp_path):
    large = _synthetic(tmp_path / "large.jpg", size=(2000, 700))
    uri = image_data_uri(large, max_width=1400)
    payload = base64.b64decode(uri.split(",", 1)[1])
    with Image.open(io.BytesIO(payload)) as image:
        assert image.width == 1400
        assert image.width < 2000
    small = _synthetic(tmp_path / "small.jpg", size=(40, 20))
    uri = image_data_uri(small, max_width=1400)
    payload = base64.b64decode(uri.split(",", 1)[1])
    with Image.open(io.BytesIO(payload)) as image:
        assert image.width == 40


def test_generator_does_not_import_vision_or_tesseract():
    source = (Path(__file__).resolve().parents[1] / "tools"
              / "build_vision_reference_html.py").read_text(encoding="utf-8")
    assert "import vision" not in source
    assert "read_crop" not in source
    assert "pytesseract" not in source
