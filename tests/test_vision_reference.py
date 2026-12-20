# -*- coding: utf-8 -*-
"""Форма эталона: пять фото, пустые значения, инструкция."""
from pathlib import Path

from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parents[1]
FORM = ROOT / "docs" / "metrics" / "vision-reference-2026-12-20.xlsx"


def test_reference_form_is_blank_and_has_five_photos():
    workbook = load_workbook(FORM, read_only=True)
    try:
        sheet = workbook["Эталон"]
        headers = [sheet.cell(row=1, column=column).value for column in range(1, 7)]
        assert headers == ["ID фото", "Поле", "Значение (вписать человеку)",
                           "Примечание", "rect", "orientation"]
        rows = list(sheet.iter_rows(min_row=2, values_only=True))
        photos = sorted({row[0] for row in rows if row[0]})
        assert photos == ["photo_%02d" % number for number in range(2, 7)]
        assert all(not row[2] and not row[4] and not row[5] for row in rows if row[0])
        assert "Инструкция" in workbook.sheetnames
    finally:
        workbook.close()


def test_reference_form_has_instruction():
    workbook = load_workbook(FORM, read_only=True)
    try:
        text = "\n".join(str(cell) for row in workbook["Инструкция"].iter_rows(
            values_only=True) for cell in row if cell)
    finally:
        workbook.close()
    assert "Заполненную форму" in text
    assert "ПДн" in text
    assert "rect" in text and "orientation" in text
