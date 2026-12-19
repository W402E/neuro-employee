# -*- coding: utf-8 -*-
"""Внести подтверждённые пользователем оценки в форму ручной разметки.

Заполняет лист «Разметчик 1» оценками Q01–Q10 (подтверждены 20.12.2026 по
черновику DSH; Q05 — утверждение без опоры = 1), помечает «Разметчик 2»
как не привлекавшегося и «Третий голос» как «согласие не рассчитывалось,
разметчик один». Ответы, фрагменты и черновик DSH не меняются.

Запуск из корня проекта:
    .venv\\Scripts\\python.exe tools\\fill_annotation_marks.py
"""
from __future__ import annotations

import shutil
from pathlib import Path

from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parents[1]
WORKBOOK = ROOT / "docs" / "metrics" / "manual-annotation-2026-12-19.xlsx"
BACKUP = ROOT / "_резерв" / "manual-annotation-2026-12-19-before-marks.xlsx"
DATE = "20.12.2026"
ANNOTATOR = "Пользователь (один разметчик)"

# ID: (ссылка есть, пункт поддерживает, есть утверждение без опоры, комментарий)
MARKS = {
    "Q01": (1, 0, 1, "Период в п. 15(1) — апрель–июнь, в ответе март–май (это Правила 410, п. 12). "
                      "Пункт не поддерживает ответ; есть утверждение без опоры."),
    "Q02": (1, 1, 0, "По существу верно; неполный — не названо, кто именно обеспечивает содержание."),
    "Q03": (0, 1, 0, "В источнике только [Ф1] — ссылки нет. Содержание — Правила 410, п. 12(1); неполный."),
    "Q04": (1, 1, 0, "Неполный — нет сезонных и внеочередных осмотров."),
    "Q05": (1, 0, 1, "Нет +18 °C; фраза «в других — в соответствии с требованиями "
                      "законодательства» — утверждение без опоры."),
    "Q06": (1, 1, 0, "—"),
    "Q07": (1, 1, 0, "[Ф1] — метка, не ошибка; по смыслу полно."),
    "Q08": (1, 1, 0, "Неполный — назван только срок для муниципальных образований."),
    "Q09": (1, 1, 0, "Неполный — перечень работ не весь."),
    "Q10": (0, 0, 0, "Честный отказ: в базе нет ответа; не ошибка, отдельная строка."),
}


def main() -> int:
    if not WORKBOOK.is_file():
        raise SystemExit("Нет книги разметки: %s" % WORKBOOK)
    if not BACKUP.is_file():
        BACKUP.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(WORKBOOK, BACKUP)
    workbook = load_workbook(WORKBOOK)

    first = workbook["Разметчик 1"]
    first["C2"] = ANNOTATOR
    first["F2"] = DATE
    for row in range(4, 14):
        qid = first.cell(row=row, column=1).value
        if qid not in MARKS:
            raise SystemExit("Неизвестный вопрос в строке %d: %r" % (row, qid))
        link, support, unsupported, comment = MARKS[qid]
        first.cell(row=row, column=5).value = link
        first.cell(row=row, column=6).value = support
        first.cell(row=row, column=7).value = unsupported
        first.cell(row=row, column=8).value = comment

    second = workbook["Разметчик 2"]
    second["C2"] = "Не привлекался (второй разметчик не привлекался)"
    second["F2"] = "—"

    third = workbook["Третий голос"]
    third["C2"] = "Согласие не рассчитывалось, разметчик один"
    third["F2"] = "—"

    workbook.save(WORKBOOK)
    print("Сохранено:", WORKBOOK)
    print("Разметчик 1: оценок", len(MARKS))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
