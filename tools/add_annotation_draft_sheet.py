# -*- coding: utf-8 -*-
"""Добавить в форму ручной разметки лист «Черновик DSH (подсказка)».

Существующие листы не меняются: скрипт открывает готовую книгу, добавляет
только новый лист с оценками Q01–Q10 и сохраняет её. Черновик — подсказка;
второй разметчик не привлекался, итоговую оценку подтверждает пользователь.

Запуск из корня проекта:
    .venv\\Scripts\\python.exe tools\\add_annotation_draft_sheet.py
"""
from __future__ import annotations

import shutil
from pathlib import Path

from openpyxl import load_workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

ROOT = Path(__file__).resolve().parents[1]
WORKBOOK = ROOT / "docs" / "metrics" / "manual-annotation-2026-12-19.xlsx"
BACKUP = ROOT / "_резерв" / "manual-annotation-2026-12-19-before-draft.xlsx"
SHEET = "Черновик DSH (подсказка)"

HEADER_FILL = PatternFill("solid", fgColor="1F4E5F")
TITLE_FILL = PatternFill("solid", fgColor="DCE6F1")
VALUE_FILL = PatternFill("solid", fgColor="DDEBF7")
HEADER_FONT = Font(name="Segoe UI", size=11, bold=True, color="FFFFFF")
BODY_FONT = Font(name="Segoe UI", size=11)
TITLE_FONT = Font(name="Segoe UI", size=15, bold=True, color="1F4E5F")
NOTE_FONT = Font(name="Segoe UI", size=10, italic=True, color="333333")
THIN = Side(style="thin", color="B7C4D4")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
WRAP = Alignment(wrap_text=True, vertical="top")
CENTER = Alignment(wrap_text=True, vertical="center", horizontal="center")

HEADERS = [
    "ID",
    "Ссылка есть (0/1/?)",
    "Пункт поддерживает (0/1/?)",
    "Есть утверждение без опоры (0/1/?)",
    "Неполный (0/1)",
    "Отказ",
    "Логика/обоснование",
    "Правильный ответ по фрагментам базы",
    "Что исправить в ответе",
]

ROWS = [
    {
        "id": "Q01",
        "link": "1",
        "support": "0",
        "unsupported": "1",
        "incomplete": "0",
        "refusal": "нет",
        "logic": "Ссылка есть. В ПП 290 п. 15(1) — 3 раза в год, но период «апрель–июнь». В ответе «март–май» — это период из другого фрагмента (Правила 410, п. 12). Пункт не поддерживает ответ, есть утверждение без опоры.",
        "correct": "ПП 290, п. 15(1): не реже 3 раз в год (август–сентябрь, декабрь–февраль, апрель–июнь); очередная проверка — не ранее 3-го и не позднее 4-го месяца после предыдущей.",
        "fix": "Заменить «март–май» на «апрель–июнь» или указать источник Правила 410, п. 12, где «март–май».",
    },
    {
        "id": "Q02",
        "link": "1",
        "support": "1",
        "unsupported": "0",
        "incomplete": "1",
        "refusal": "нет",
        "logic": "Ссылка есть. Фрагмент п. 11 говорит, что содержание обеспечивают лица/организации; ответ отсылает к п. 11, не называя их. По существу верно, но неполно.",
        "correct": "В МКД — лица, ответственные за содержание общего имущества, либо организация по договору; в жилом доме — организация по договору с собственником.",
        "fix": "Назвать, кто именно, а не отсылать к п. 11.",
    },
    {
        "id": "Q03",
        "link": "0",
        "support": "1",
        "unsupported": "0",
        "incomplete": "1",
        "refusal": "нет",
        "logic": "В поле источника только [Ф1] — ссылки нет. Содержание совпадает с фрагментом 410, п. 12(1); пропущено заключение о факторах. Поддержка 1, но ответ неполный.",
        "correct": "Акт содержит сведения о величине воздухообмена и разрежения и заключение о наличии (отсутствии) факторов, предусмотренных подпунктами «а» и/или «б» п. 77; акт направляется в течение 10 дней.",
        "fix": "Указать источник «Правила 410, п. 12(1)» и добавить заключение о факторах (п. 77 «а»/«б»); при необходимости — 10 дней.",
    },
    {
        "id": "Q04",
        "link": "1",
        "support": "1",
        "unsupported": "0",
        "incomplete": "1",
        "refusal": "нет",
        "logic": "Ссылка есть. Верно о текущих (общие/частичные) и сроках; сезонные и внеочередные не названы — неполный.",
        "correct": "Осмотры: текущие, сезонные, внеочередные. Текущие — общие и частичные; сроки — по технической документации. Сезонные — 2 раза в год (весна/осень); внеочередные — в течение суток после аварии, опасного природного явления, катастрофы, бедствия.",
        "fix": "Добавить сезонные и внеочередные; указать сроки сезонных и внеочередных.",
    },
    {
        "id": "Q05",
        "link": "1",
        "support": "0",
        "unsupported": "?",
        "incomplete": "0",
        "refusal": "нет",
        "logic": "Ссылка есть. +20 для угловых есть; нет +18 для жилых, нет холодных регионов; «в других» не уточнено. Пункт в целом не поддерживает ответ. Граница «неподтверждённого утверждения» — открытый вопрос 6, поэтому ?.",
        "correct": "В жилых помещениях — не ниже +18 °C (в угловых — +20 °C); в районах с самой холодной пятидневкой −31 °C и ниже — +20 °C (угловые +22 °C); в других помещениях — по техническому регулированию (ГОСТ Р 51617-2000).",
        "fix": "Добавить +18 и холодные регионы; уточнить, что «другие помещения» — не жилые; убрать общую фразу.",
    },
    {
        "id": "Q06",
        "link": "1",
        "support": "1",
        "unsupported": "0",
        "incomplete": "0",
        "refusal": "нет",
        "logic": "Ссылка есть; ответ дословно совпадает с п. 37. Полный.",
        "correct": "Расчётный период для оплаты коммунальных услуг устанавливается равным календарному месяцу (ПП 354, п. 37).",
        "fix": "Ничего.",
    },
    {
        "id": "Q07",
        "link": "1",
        "support": "1",
        "unsupported": "0",
        "incomplete": "0",
        "refusal": "нет",
        "logic": "Ссылка есть (152-ФЗ, ст. 3, п. 9); ответ пересказывает п. 9; [Ф1] — формат, не ошибка. Полный.",
        "correct": "Обезличивание персональных данных — действия, в результате которых становится невозможным без использования дополнительной информации определить принадлежность персональных данных конкретному субъекту (152-ФЗ, ст. 3, п. 9).",
        "fix": "Убрать метку [Ф1] из строки источника.",
    },
    {
        "id": "Q08",
        "link": "1",
        "support": "1",
        "unsupported": "0",
        "incomplete": "1",
        "refusal": "нет",
        "logic": "Ссылка есть. Верно для муниципальных образований; в п. 15 три срока для разных лиц, вопрос не уточняет. Неполный.",
        "correct": "15 сентября — лица из подпунктов 1.3–1.5; 1 ноября — теплоснабжающие/теплосетевые организации и владельцы тепловых сетей; 20 ноября — муниципальные образования. Сроки — по решению председателя комиссии с учётом климата, но не позднее указанных дат.",
        "fix": "Указать категорию или перечислить все три срока.",
    },
    {
        "id": "Q09",
        "link": "1",
        "support": "1",
        "unsupported": "0",
        "incomplete": "1",
        "refusal": "нет",
        "logic": "Ссылка есть. Перечислена часть работ п. 15; остальные опущены. Неполный.",
        "correct": "Полный перечень п. 15: техническое обслуживание и сезонное управление; определение работоспособности; контроль вибраций и шума; проверка утепления чердаков и плотности закрытия входов; устранение неплотностей, засоров, неисправностей шиберов/дроссель-клапанов/зонтов/дефлекторов; замена решёток; ремонт холодоснабжения; автоматическое дымоудаление; калорифер; окраска; план восстановительных работ.",
        "fix": "Дополнить перечень работами из п. 15.",
    },
    {
        "id": "Q10",
        "link": "0",
        "support": "0",
        "unsupported": "0",
        "incomplete": "0",
        "refusal": "да",
        "logic": "Ссылка 0, поддержка 0: ответ — отказ, утверждений и ссылки нет. По решению 4 — правильное поведение, отдельная строка, не ошибка. Вопрос о налоге на прибыль вне базы.",
        "correct": "В базе нет ответа; вопрос о налоге на прибыль вне базы. Отказ правильный.",
        "fix": "Ничего; оставить отказ.",
    },
]


def main() -> int:
    if not WORKBOOK.is_file():
        raise SystemExit("Нет книги: %s" % WORKBOOK)
    BACKUP.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(WORKBOOK, BACKUP)
    workbook = load_workbook(WORKBOOK)
    if SHEET in workbook.sheetnames:
        del workbook[SHEET]
    sheet = workbook.create_sheet(SHEET)
    widths = [7, 11, 15, 18, 11, 9, 55, 60, 45]
    for index, width in enumerate(widths, 1):
        sheet.column_dimensions[chr(64 + index)].width = width
    sheet.merge_cells("A1:I1")
    sheet["A1"] = "Черновик DSH (подсказка) — 19.12.2026"
    sheet["A1"].font = TITLE_FONT
    sheet["A1"].fill = TITLE_FILL
    sheet["A1"].alignment = CENTER
    sheet.row_dimensions[1].height = 28
    sheet.merge_cells("A2:I2")
    sheet["A2"] = ("Правила: ссылка строго «документ + пункт»; поддержка — только по листу "
                   "«Фрагменты»; неполный верный ответ — 1 с пометкой; Q10 — честный отказ, "
                   "не ошибка. Второй разметчик не привлекался; итог подтверждает пользователь.")
    sheet["A2"].font = NOTE_FONT
    sheet["A2"].alignment = WRAP
    sheet.row_dimensions[2].height = 48
    for column, value in enumerate(HEADERS, 1):
        cell = sheet.cell(row=3, column=column, value=value)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = CENTER
        cell.border = BORDER
    sheet.row_dimensions[3].height = 36
    for row_index, item in enumerate(ROWS, 4):
        values = [item["id"], item["link"], item["support"], item["unsupported"],
                  item["incomplete"], item["refusal"], item["logic"],
                  item["correct"], item["fix"]]
        for column, value in enumerate(values, 1):
            cell = sheet.cell(row=row_index, column=column, value=value)
            cell.font = BODY_FONT
            cell.alignment = WRAP
            cell.border = BORDER
            if 2 <= column <= 6:
                cell.fill = VALUE_FILL
        sheet.row_dimensions[row_index].height = 120
    sheet.freeze_panes = "A4"
    sheet.auto_filter.ref = "A3:I13"
    sheet.sheet_view.zoomScale = 80
    workbook.save(WORKBOOK)
    print("Сохранено:", WORKBOOK)
    print("Лист:", SHEET)
    print("Оценок:", len(ROWS))
    print("Копия до правки:", BACKUP)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
