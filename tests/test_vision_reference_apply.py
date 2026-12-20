# -*- coding: utf-8 -*-
"""Заполнение эталона из JSON и расчёт точности VLM на временных файлах."""
import json
from decimal import Decimal

from openpyxl import load_workbook

from tools import build_vision_reference_form
from tools.vision_reference_apply import (
    apply_reference,
    extract_numbers,
    fill_workbook,
    read_reference_rows,
    reference_numbers,
)


def _form(tmp_path):
    path = tmp_path / "form.xlsx"
    build_vision_reference_form.build(path=path)
    return path


def _json(path, items):
    path.write_text(json.dumps(items, ensure_ascii=False), encoding="utf-8")
    return path


def _raw(folder, photo, rounds):
    folder.mkdir(parents=True, exist_ok=True)
    for number, text in enumerate(rounds, 1):
        (folder / ("%s_round%d.txt" % (photo, number))).write_text(text, encoding="utf-8")


def test_extract_numbers_normalizes_like_stage0():
    assert extract_numbers("3 200,40") == [Decimal("3200.40")]
    assert extract_numbers("2 494,71 ₽") == [Decimal("2494.71")]
    assert extract_numbers("15.04.2023") == [Decimal("15.04"), Decimal("2023")]
    assert extract_numbers("150/44") == [Decimal("150"), Decimal("44")]
    assert extract_numbers("1. 148\n2. 301", strip_lists=True) == [
        Decimal("148"), Decimal("301")]
    assert extract_numbers("не видно") == []


def test_apply_reads_old_json_without_rect_and_writes_accuracy(tmp_path):
    form = _form(tmp_path)
    raw = tmp_path / "raw"
    _raw(raw, "photo_02", [
        "1. 4321\n2. 55\n3. 66\n4. 9999",
        "1. 4321\n2. 55\n3. 66\n4. 9999",
    ])
    source = _json(tmp_path / "vision-reference-filled.json", [
        {"photo": "photo_02", "field": "сумма", "value": "4 321,00", "note": "тест"},
        {"photo": "photo_02", "field": "АД", "value": "55/66", "note": ""},
    ])
    report = tmp_path / "vision-accuracy.md"
    result = apply_reference(source, form_path=form, raw_dir=raw, report_path=report)
    assert result["status"] == "ok"
    assert result["fill"]["filled"] == 2
    assert result["fill"]["appended"] == 0
    assert report.is_file()

    workbook = load_workbook(form, read_only=True)
    try:
        sheet = workbook["Эталон"]
        assert sheet.cell(row=2, column=2).value == "сумма"
        assert sheet.cell(row=2, column=3).value == "4 321,00"
        assert sheet.cell(row=2, column=4).value == "тест"
        assert sheet.cell(row=3, column=2).value == "АД"
        assert sheet.cell(row=3, column=3).value == "55/66"
        assert sheet.cell(row=4, column=2).value is None
        assert sheet.cell(row=2, column=5).value is None
        assert sheet.cell(row=2, column=6).value is None
    finally:
        workbook.close()

    text = report.read_text(encoding="utf-8")
    assert "photo_02" in text
    assert "Полнота" in text
    assert "Точность прочитанного" in text
    assert "9999" not in text
    assert "4321" not in text
    assert "4 321" not in text
    assert "АД" not in text
    assert "тест" not in text
    bucket = result["accuracy"]["overall"][1]
    assert bucket["reference"] == 3
    assert bucket["matched"] == 3
    assert bucket["extra"] == 1
    assert bucket["recall"] == 1.0
    assert bucket["precision"] == 0.75


def test_apply_writes_rect_and_orientation(tmp_path):
    form = _form(tmp_path)
    raw = tmp_path / "raw"
    _raw(raw, "photo_02", ["1. 10\n2. 20", "1. 10\n2. 20"])
    source = _json(tmp_path / "vision-reference-filled.json", [
        {"photo": "photo_02", "field": "сумма", "value": "10 000", "note": "",
         "rect": {"x": 0.1, "y": 0.2, "w": 0.3, "h": 0.4}, "orientation": 90},
        {"photo": "photo_02", "field": "показание", "value": "20 000", "note": "рука",
         "rect": {"x": 0.2, "y": 0.1, "w": 0.4, "h": 0.3}, "orientation": 90},
    ])
    report = tmp_path / "accuracy.md"
    result = apply_reference(source, form_path=form, raw_dir=raw, report_path=report)
    assert result["status"] == "ok"
    workbook = load_workbook(form, read_only=True)
    try:
        sheet = workbook["Эталон"]
        assert sheet.cell(row=2, column=5).value == '{"x":0.1,"y":0.2,"w":0.3,"h":0.4}'
        assert sheet.cell(row=2, column=6).value == 90
        assert sheet.cell(row=3, column=5).value == '{"x":0.2,"y":0.1,"w":0.4,"h":0.3}'
        assert sheet.cell(row=3, column=6).value == 90
    finally:
        workbook.close()
    rows = [row for row in read_reference_rows(form) if row["photo"] == "photo_02"]
    assert rows[0]["rect"] == '{"x":0.1,"y":0.2,"w":0.3,"h":0.4}'
    assert rows[0]["orientation"] == "90"
    assert rows[1]["rect"] == '{"x":0.2,"y":0.1,"w":0.4,"h":0.3}'


def test_apply_keeps_duplicate_fields_in_order(tmp_path):
    form = _form(tmp_path)
    items = [
        {"photo": "photo_02", "field": "АД", "value": "150/44", "note": ""},
        {"photo": "photo_02", "field": "АД", "value": "160/50", "note": ""},
    ]
    fill_workbook(form, items)
    rows = [row for row in read_reference_rows(form) if row["photo"] == "photo_02"]
    assert [row["field"] for row in rows[:2]] == ["АД", "АД"]
    assert [row["value"] for row in rows[:2]] == ["150/44", "160/50"]
    assert rows[2]["field"] == ""


def test_apply_adds_rows_beyond_ten(tmp_path):
    form = _form(tmp_path)
    items = [{"photo": "photo_02", "field": "поле %d" % index,
              "value": str(index), "note": ""} for index in range(1, 12)]
    stats = fill_workbook(form, items)
    assert stats["filled"] == 11
    assert stats["appended"] == 1
    rows = [row for row in read_reference_rows(form) if row["photo"] == "photo_02"]
    assert len(rows) == 11
    assert rows[-1]["field"] == "поле 11"


def test_apply_replaces_photo_block_on_rerun(tmp_path):
    form = _form(tmp_path)
    fill_workbook(form, [
        {"photo": "photo_02", "field": "первое", "value": "1", "note": ""},
        {"photo": "photo_02", "field": "второе", "value": "2", "note": ""},
    ])
    fill_workbook(form, [
        {"photo": "photo_02", "field": "только", "value": "3", "note": ""},
    ])
    rows = [row for row in read_reference_rows(form) if row["photo"] == "photo_02"]
    assert rows[0]["field"] == "только"
    assert rows[1]["field"] == ""
    assert rows[1]["value"] == ""


def test_apply_reports_unfilled_without_json(tmp_path):
    form = _form(tmp_path)
    report = tmp_path / "accuracy.md"
    result = apply_reference(tmp_path / "нет.json", form_path=form,
                             raw_dir=tmp_path / "raw", report_path=report)
    assert result["status"] == "unfilled"
    assert "эталон не заполнен" in result["message"]
    assert not report.exists()


def test_apply_reports_empty_json(tmp_path):
    form = _form(tmp_path)
    source = _json(tmp_path / "empty.json", [])
    report = tmp_path / "accuracy.md"
    result = apply_reference(source, form_path=form, raw_dir=tmp_path / "raw",
                             report_path=report)
    assert result["status"] == "unfilled"
    assert "эталон не заполнен" in result["message"]
    assert not report.exists()


def test_apply_marks_words_as_not_numbers(tmp_path):
    form = _form(tmp_path)
    source = _json(tmp_path / "vision-reference-filled.json", [
        {"photo": "photo_02", "field": "поле", "value": "не видно", "note": ""},
    ])
    report = tmp_path / "accuracy.md"
    result = apply_reference(source, form_path=form, raw_dir=tmp_path / "raw",
                             report_path=report)
    assert result["status"] == "unfilled"
    assert "нет чисел" in result["message"]
    assert not report.exists()
    rows = [row for row in read_reference_rows(form) if row["photo"] == "photo_02"]
    assert rows[0]["value"] == "не видно"


def test_reference_numbers_are_unique_and_ignore_words():
    rows = [
        {"photo": "photo_02", "field": "a", "value": "3 200,40"},
        {"photo": "photo_02", "field": "b", "value": "3200.40"},
        {"photo": "photo_02", "field": "c", "value": "не видно"},
    ]
    numbers, rows_with_field, rows_with_number = reference_numbers(rows)
    assert numbers["photo_02"] == {Decimal("3200.40")}
    assert rows_with_field == 3
    assert rows_with_number == 2
