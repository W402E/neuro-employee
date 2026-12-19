# -*- coding: utf-8 -*-
"""Собрать форму ручной разметки ответов по законам.

Вход: docs/metrics/answers-<дата>.json (tools/annotation_answers.py).
Выход: docs/metrics/manual-annotation-<дата>.xlsx.

Форма — для двух независимых разметчиков и третьего голоса. Заполняются
только светло-жёлтые клетки; вопрос, ответ и источник не меняются.
"""
from __future__ import annotations

import json
import sys
from datetime import date
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "docs" / "metrics" / ("answers-%s.json" % date.today().isoformat())
TARGET = ROOT / "docs" / "metrics" / ("manual-annotation-%s.xlsx" % date.today().isoformat())

HEADER_FILL = PatternFill("solid", fgColor="1F4E5F")
INPUT_FILL = PatternFill("solid", fgColor="FFF2CC")
TITLE_FILL = PatternFill("solid", fgColor="DCE6F1")
HEADER_FONT = Font(name="Segoe UI", size=12, bold=True, color="FFFFFF")
BODY_FONT = Font(name="Segoe UI", size=12)
TITLE_FONT = Font(name="Segoe UI", size=16, bold=True, color="1F4E5F")
NOTE_FONT = Font(name="Segoe UI", size=12)
THIN = Side(style="thin", color="B7C4D4")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
WRAP = Alignment(wrap_text=True, vertical="top")
CENTER = Alignment(wrap_text=True, vertical="center", horizontal="center")


def style_header(ws, row, columns):
    for column in range(1, columns + 1):
        cell = ws.cell(row=row, column=column)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = CENTER
        cell.border = BORDER


def style_body(ws, first_row, last_row, columns):
    for row in range(first_row, last_row + 1):
        for column in range(1, columns + 1):
            cell = ws.cell(row=row, column=column)
            cell.font = BODY_FONT
            cell.alignment = WRAP
            cell.border = BORDER


def widths(ws, values):
    for index, value in enumerate(values, 1):
        ws.column_dimensions[get_column_letter(index)].width = value


def instruction_sheet(ws, payload):
    ws.title = "Инструкция"
    widths(ws, [4, 22, 22, 22, 22, 22])
    ws.merge_cells("A1:F1")
    title = ws["A1"]
    title.value = "Ручная разметка ответов по законам — %s" % payload.get("date", "")
    title.font = TITLE_FONT
    title.fill = TITLE_FILL
    title.alignment = CENTER
    ws.row_dimensions[1].height = 30

    paragraphs = [
        ("Что это", "Проверяем ответы модели по законам: ссылка на пункт, опора на пункт "
                    "и неподтверждённые утверждения. Это ручная работа: числа и смысл "
                    "проверяет человек, а не программа."),
        ("Где ответы", "Лист «Ответы» — вопрос, ответ, источник модели и автоматические "
                       "проверки. Лист «Фрагменты» — тексты, которые модель видела. "
                       "Листы «Разметчик 1» и «Разметчик 2» — форма для заполнения."),
        ("Что заполнять", "Только светло-жёлтые клетки. Вопрос, ответ и источник не меняйте."),
        ("Ссылка есть (0/1/?)", "1 — названный документ и пункт есть в базе; 0 — пункта нет "
                                "или ссылка не названа; ? — проверить не смог."),
        ("Пункт поддерживает (0/1/?)", "1 — названный пункт подтверждает все фактические "
                                        "утверждения ответа; 0 — не подтверждает; ? — сомневаюсь."),
        ("Есть утверждение без опоры (0/1/?)", "1 — хотя бы одно фактическое утверждение "
                                              "не опирается на названный пункт; 0 — все опираются; "
                                              "? — сомневаюсь."),
        ("Отказ", "Если модель написала «В базе нет ответа», в трёх клетках поставьте «?» "
                  "и напишите в комментарии «отказ». Как считать отказ — отдельное решение, "
                  "оно описано в docs/metrics/ambiguities-2026-12-19.md."),
        ("Два разметчика", "Заполняйте листы «Разметчик 1» и «Разметчик 2» независимо, "
                           "не сверяясь друг с другом. Расхождения разбирает третий голос "
                           "на листе «Третий голос»."),
        ("Как вернуть", "Пришлите этот файл целиком. Если второго разметчика нет — так и "
                        "напишите: без двух независимых оценок нельзя считать согласие."),
        ("Спорные места", "Список неоднозначностей — docs/metrics/ambiguities-2026-12-19.md. "
                          "Там же — что именно должен решить человек."),
    ]
    row = 3
    for heading, text in paragraphs:
        ws.cell(row=row, column=1, value="")
        ws.cell(row=row, column=2, value=heading).font = Font(name="Segoe UI", size=11, bold=True,
                                                             color="1F4E5F")
        ws.merge_cells(start_row=row, start_column=2, end_row=row, end_column=6)
        ws.cell(row=row, column=2).alignment = WRAP
        row += 1
        ws.merge_cells(start_row=row, start_column=2, end_row=row, end_column=6)
        cell = ws.cell(row=row, column=2, value=text)
        cell.font = NOTE_FONT
        cell.alignment = WRAP
        ws.row_dimensions[row].height = 36 if len(text) < 150 else 48
        row += 2
    ws.cell(row=row, column=2,
            value="Дата формы: %s · Модель: %s · Вопросов: %s"
                  % (payload.get("date", ""), payload.get("model", ""),
                     len(payload.get("questions", [])))).font = NOTE_FONT


def answers_sheet(ws, payload):
    ws.title = "Ответы"
    headers = ["ID", "Вопрос", "Ответ", "Источник модели", "Ссылка в базе (авто)",
               "Чисел вне базы", "Отказ", "Фрагментов"]
    ws.append(headers)
    style_header(ws, 1, len(headers))
    for item in payload.get("questions", []):
        ws.append([
            item.get("id", ""),
            item.get("question", ""),
            item.get("answer", item.get("error", "")),
            item.get("source", ""),
            "да" if item.get("source_ok") else "нет",
            ", ".join(item.get("numbers_outside") or []) or "—",
            "да" if item.get("refusal") else "нет",
            len(item.get("matches", [])),
        ])
    last = max(ws.max_row, 2)
    style_body(ws, 2, last, len(headers))
    widths(ws, [8, 42, 68, 38, 16, 16, 10, 11])
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = "A1:H%d" % last
    for row in range(2, last + 1):
        ws.row_dimensions[row].height = 90
    ws.sheet_view.zoomScale = 85


def fragments_sheet(ws, payload):
    ws.title = "Фрагменты"
    headers = ["ID", "Документ", "Пункт", "Текст фрагмента"]
    ws.append(headers)
    style_header(ws, 1, len(headers))
    for item in payload.get("questions", []):
        for match in item.get("matches", []):
            ws.append([
                item.get("id", ""),
                match.get("document", ""),
                match.get("clause", ""),
                match.get("text", ""),
            ])
    last = max(ws.max_row, 2)
    style_body(ws, 2, last, len(headers))
    widths(ws, [8, 42, 20, 110])
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = "A1:D%d" % last
    for row in range(2, last + 1):
        ws.row_dimensions[row].height = 76
    ws.sheet_view.zoomScale = 85


def annotator_sheet(ws, payload, title):
    ws.title = title
    widths(ws, [7, 38, 66, 32, 12, 16, 18, 38])
    ws.merge_cells("A1:H1")
    ws["A1"].value = "%s — независимая разметка" % title
    ws["A1"].font = TITLE_FONT
    ws["A1"].fill = TITLE_FILL
    ws["A1"].alignment = CENTER
    ws.row_dimensions[1].height = 28
    ws["B2"] = "Имя разметчика:"
    ws["C2"].fill = INPUT_FILL
    ws["E2"] = "Дата:"
    ws["F2"].fill = INPUT_FILL
    for cell in ("B2", "E2"):
        ws[cell].font = BODY_FONT
        ws[cell].alignment = WRAP
    headers = ["ID", "Вопрос", "Ответ", "Источник модели",
               "Ссылка есть (0/1/?)", "Пункт поддерживает (0/1/?)",
               "Есть утверждение без опоры (0/1/?)", "Комментарий"]
    ws.append([])
    for column, value in enumerate(headers, 1):
        ws.cell(row=3, column=column, value=value)
    style_header(ws, 3, len(headers))
    for item in payload.get("questions", []):
        ws.append([
            item.get("id", ""),
            item.get("question", ""),
            item.get("answer", item.get("error", "")),
            item.get("source", ""),
            "",
            "",
            "",
            "",
        ])
    last = max(ws.max_row, 4)
    style_body(ws, 4, last, len(headers))
    validation = DataValidation(type="list", formula1='"0,1,?"', allow_blank=True)
    validation.error = "Введите 0, 1 или ?"
    validation.errorTitle = "Неверное значение"
    ws.add_data_validation(validation)
    validation.add("E4:G%d" % last)
    for row in range(4, last + 1):
        for column in "EFGH":
            ws["%s%d" % (column, row)].fill = INPUT_FILL
        ws.row_dimensions[row].height = 92
    ws.freeze_panes = "A4"
    ws.auto_filter.ref = "A3:H%d" % last
    ws.sheet_view.zoomScale = 80


def third_voice_sheet(ws, payload):
    ws.title = "Третий голос"
    widths(ws, [7, 36, 10, 10, 12, 12, 14, 14, 14, 16, 38, 18, 12])
    ws.merge_cells("A1:M1")
    ws["A1"].value = "Третий голос — разбор расхождений"
    ws["A1"].font = TITLE_FONT
    ws["A1"].fill = TITLE_FILL
    ws["A1"].alignment = CENTER
    ws.row_dimensions[1].height = 28
    ws["B2"] = "Имя:"
    ws["C2"].fill = INPUT_FILL
    ws["E2"] = "Дата:"
    ws["F2"].fill = INPUT_FILL
    for cell in ("B2", "E2"):
        ws[cell].font = BODY_FONT
    headers = ["ID", "Вопрос", "Ссылка 1", "Ссылка 2", "Поддержка 1", "Поддержка 2",
               "Неподтв. 1", "Неподтв. 2", "Итог по ссылке (0/1/?)",
               "Итог по неподтв. (0/1/?)", "Комментарий", "Имя", "Дата"]
    ws.append([])
    for column, value in enumerate(headers, 1):
        ws.cell(row=3, column=column, value=value)
    style_header(ws, 3, len(headers))
    for item in payload.get("questions", []):
        ws.append([item.get("id", ""), item.get("question", "")] + [""] * 11)
    last = max(ws.max_row, 4)
    style_body(ws, 4, last, len(headers))
    validation = DataValidation(type="list", formula1='"0,1,?"', allow_blank=True)
    validation.error = "Введите 0, 1 или ?"
    validation.errorTitle = "Неверное значение"
    ws.add_data_validation(validation)
    validation.add("C4:J%d" % last)
    for row in range(4, last + 1):
        for column in "CDEFGHIJKLM":
            ws["%s%d" % (column, row)].fill = INPUT_FILL
        ws.row_dimensions[row].height = 68
    ws.freeze_panes = "A4"
    ws.auto_filter.ref = "A3:M%d" % last
    ws.sheet_view.zoomScale = 80


def write_answers_markdown(payload, target):
    lines = [
        "# Ответы модели для ручной разметки — %s" % payload.get("date", ""),
        "",
        "Модель: %s. Вопросов: %s. Записей в базе: %s."
        % (payload.get("model", ""), len(payload.get("questions", [])),
           payload.get("base_records", "")),
        "",
        "Полные фрагменты, которые видела модель, — в `manual-annotation-2026-12-19.xlsx` "
        "(лист «Фрагменты») и в `answers-2026-12-19.json`.",
        "",
        "Автопроверка — это проверка кодом, а не ручная оценка: ссылка на пункт, числа вне базы, "
        "отказ. Она не заменяет разметку.",
        "",
    ]
    for item in payload.get("questions", []):
        lines += [
            "## %s" % item.get("id", ""),
            "",
            "**Вопрос:** %s" % item.get("question", ""),
            "",
            "**Ответ:** %s" % item.get("answer", item.get("error", "")),
            "",
            "**Источник модели:** %s" % (item.get("source") or "—"),
            "",
            "**Автопроверка:** ссылка на пункт — %s; чисел вне базы — %s; отказ — %s."
            % ("да" if item.get("source_ok") else "нет",
               ", ".join(item.get("numbers_outside") or []) or "нет",
               "да" if item.get("refusal") else "нет"),
            "",
        ]
    target.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    if not SOURCE.is_file():
        print("Нет файла ответов:", SOURCE)
        return 1
    payload = json.loads(SOURCE.read_text(encoding="utf-8"))
    if not payload.get("questions"):
        print("В файле нет вопросов.")
        return 1
    workbook = Workbook()
    instruction_sheet(workbook.active, payload)
    answers_sheet(workbook.create_sheet(), payload)
    fragments_sheet(workbook.create_sheet(), payload)
    annotator_sheet(workbook.create_sheet(), payload, "Разметчик 1")
    annotator_sheet(workbook.create_sheet(), payload, "Разметчик 2")
    third_voice_sheet(workbook.create_sheet(), payload)
    TARGET.parent.mkdir(parents=True, exist_ok=True)
    workbook.save(TARGET)
    markdown = TARGET.with_suffix(".md")
    write_answers_markdown(payload, markdown)
    print("Сохранено:", TARGET)
    print("Сохранено:", markdown)
    print("Вопросов:", len(payload.get("questions", [])))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

