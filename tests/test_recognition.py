# -*- coding: utf-8 -*-
"""OCR: настройки Tesseract, уверенность из TSV и подготовка изображения."""
from pathlib import Path

import pytest

import recognition


def test_tesseract_args_use_lstm_and_keep_spaces(monkeypatch, tmp_path):
    monkeypatch.setattr(recognition, "tessdata_dir", lambda: str(tmp_path))
    args = recognition._tesseract_args("tesseract.exe", "page.png", "text", "6")
    assert "--oem" in args and args[args.index("--oem") + 1] == "1"
    assert "--psm" in args and args[args.index("--psm") + 1] == "6"
    assert "preserve_interword_spaces=1" in args
    assert "tessedit_create_tsv=1" in args
    assert "tessedit_create_txt=1" in args
    assert "--tessdata-dir" in args


def test_digit_whitelist_is_only_auxiliary(monkeypatch, tmp_path):
    monkeypatch.setattr(recognition, "tessdata_dir", lambda: str(tmp_path))
    normal = recognition._tesseract_args("tesseract.exe", "page.png", "text", "6")
    digits = recognition._tesseract_args("tesseract.exe", "page.png", "text", "7",
                                         digits_only=True)
    assert not any("tessedit_char_whitelist" in item for item in normal)
    assert "tessedit_char_whitelist=0123456789" in digits


def test_tsv_confidence_reads_word_rows(tmp_path):
    path = tmp_path / "text.tsv"
    path.write_text(
        "level\tpage_num\tblock_num\tpar_num\tline_num\tword_num\tleft\ttop\twidth\theight\tconf\ttext\n"
        "5\t1\t1\t1\t1\t1\t10\t10\t50\t20\t90\tИтого\n"
        "5\t1\t1\t1\t1\t2\t70\t10\t50\t20\t50\t3200,40\n"
        "5\t1\t1\t1\t2\t1\t10\t40\t50\t20\t-1\t \n",
        encoding="utf-8")
    mean, minimum, low = recognition._tsv_confidence(str(path))
    assert mean == 70.0
    assert minimum == 50.0
    assert low == 1


def test_best_rotation_fast_path_uses_osd(monkeypatch):
    monkeypatch.setattr(recognition, "_osd_rotation", lambda path, page: 0)
    calls = []

    def fake_detail(path, page, pixels, mode, angle, timeout=120):
        calls.append(angle)
        return {"text": "Квитанция за июнь", "confidence": 90.0,
                "min_confidence": 80.0, "low_confidence": False,
                "low_words": 0, "preprocessed": False}

    monkeypatch.setattr(recognition, "_ocr_detail", fake_detail)
    text, angle = recognition.read_page_best("dummy.pdf", 1)
    assert "Квитанция" in text
    assert angle == 0
    assert calls == [0]


@pytest.mark.skipif(recognition.cv2 is None, reason="OpenCV не установлен")
def test_preprocess_writes_image(tmp_path):
    import numpy as np

    source = tmp_path / "page.png"
    target = tmp_path / "prepared.png"
    image = np.full((160, 320), 255, dtype=np.uint8)
    recognition.cv2.putText(image, "KVITANCIYA 2026", (20, 90),
                            recognition.cv2.FONT_HERSHEY_SIMPLEX, 0.8, 0, 2)
    recognition.cv2.imwrite(str(source), image)
    result = recognition._preprocess_image(str(source), str(target))
    assert result == str(target)
    assert Path(target).is_file()
