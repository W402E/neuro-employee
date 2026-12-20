# -*- coding: utf-8 -*-
"""Форма ручного эталона для 5 локальных фото: поле и значение вписывает человек."""
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

ROOT = Path(__file__).resolve().parents[1]
TARGET = ROOT / "docs" / "metrics" / "vision-reference-2026-12-20.xlsx"
PHOTOS = ["photo_%02d" % number for number in range(2, 7)]
ROWS_PER_PHOTO = 10
HEADER = ["ID фото", "Поле", "Значение (вписать человеку)", "Примечание",
          "rect", "orientation"]
HEADER_FILL = PatternFill("solid", fgColor="D9EAF7")
VALUE_FILL = PatternFill("solid", fgColor="FFF2CC")
BOLD = Font(bold=True)


def build(path=TARGET):
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Эталон"
    for column, title in enumerate(HEADER, 1):
        cell = sheet.cell(row=1, column=column, value=title)
        cell.fill = HEADER_FILL
        cell.font = BOLD
        cell.alignment = Alignment(wrap_text=True, vertical="center")
    row = 2
    for photo in PHOTOS:
        for _ in range(ROWS_PER_PHOTO):
            sheet.cell(row=row, column=1, value=photo)
            sheet.cell(row=row, column=3).fill = VALUE_FILL
            row += 1
    for column, width in enumerate((14, 32, 34, 46, 46, 14), 1):
        sheet.column_dimensions[get_column_letter(column)].width = width
    sheet.freeze_panes = "A2"
    sheet.auto_filter.ref = "A1:F%d" % (row - 1)

    info = workbook.create_sheet("Инструкция")
    lines = [
        ("Эталон полей и цифр — 20.12.2026", True),
        ("", False),
        ("Что это. Форма для ручной разметки 5 локальных фото (photo_02–photo_06).", False),
        ("Пользователь заполняет поле и значение; после этого считается точность VLM.", False),
        ("", False),
        ("Как заполнять", True),
        ("1. Одна строка — одно поле (число, слово, строка, несколько ячеек).", False),
        ("2. Колонки «Поле» и «Значение» заполняет человек; «ID фото» уже стоит.", False),
        ("3. Если поле не читается — напишите «не видно».", False),
        ("4. Не пишите ФИО, адреса, телефоны и длинные номера; для таких полей", False),
        ("   укажите «ПДн/номер» и не вносите значение.", False),
        ("5. Пустые строки можно оставить пустыми.", False),
        ("6. rect — x,y,w,h в долях исходного фото; orientation — 0/90/180/270 по часовой.", False),
        ("   Визуальная форма сохраняет их вместе с полем и значением.", False),
        ("", False),
        ("Безопасность", True),
        ("Форма создана без значений. Заполненную форму с реальными значениями", False),
        ("в git не коммитить: это локальный эталон. В отчёт идут только числа", False),
        ("точности и обезличенные идентификаторы фото.", False),
        ("", False),
        ("Порог «эталонного прочтения» в журнале подтверждений — 2 совпадения;", False),
        ("если нужно строже, используется порог 3.", False),
    ]
    for index, (text, bold) in enumerate(lines, 1):
        cell = info.cell(row=index, column=1, value=text)
        if bold:
            cell.font = BOLD
    info.column_dimensions["A"].width = 100
    path.parent.mkdir(parents=True, exist_ok=True)
    workbook.save(path)
    return path


def main():
    print(build())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
