# -*- coding: utf-8 -*-
"""Заполненный JSON эталона → лист «Эталон» XLSX и точность VLM.

Пока JSON нет или в нём нет чисел, скрипт пишет «эталон не заполнен» и не создаёт
отчёт. В отчёт идут только идентификаторы фото, счётчики и доли; значения, поля,
примечания и имена не публикуются.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from datetime import datetime
from pathlib import Path

from openpyxl import load_workbook
from openpyxl.styles import PatternFill

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import vision                         # noqa: E402
from tools.vision_stage0 import strip_list_numbers  # noqa: E402

FORM = ROOT / "docs" / "metrics" / "vision-reference-2026-12-20.xlsx"
RAW_DIR = ROOT / "tests" / "corpus_local" / "vision-stage0" / "run"
REPORT = ROOT / "docs" / "evidence" / "vision-accuracy-2026-12-20.md"
SHEET = "Эталон"
MODEL = "qwen2.5vl:3b"
VALUE_FILL = PatternFill("solid", fgColor="FFF2CC")


def clean(value):
    return "" if value is None else str(value).strip()


def normalize_text(text):
    """Для чисел: убрать пробелы-разделители тысяч, запятая — десятичная."""
    value = str(text or "").replace("\u00a0", " ").replace("\u202f", " ")
    value = re.sub(r"(?<=\d)[ \t]+(?=\d)", "", value)
    return value.replace("₽", " ").replace("руб.", " ").replace("р.", " ")


def extract_numbers(text, strip_lists=False):
    """Числа из строки: как в этапе 0, плюс «3 200,40» и дата/дробь."""
    value = str(text or "")
    if strip_lists:
        value = strip_list_numbers(value)
    return [number for number in
            (vision.parse_number(token) for token in
             re.findall(r"\d+(?:[.,]\d+)?", normalize_text(value)))
            if number is not None]


def normalize_rect(value):
    """rect → компактная строка JSON; старый JSON без rect даёт пустую строку."""
    if value in (None, ""):
        return ""
    if isinstance(value, str):
        if not value.strip():
            return ""
        try:
            value = json.loads(value)
        except (TypeError, ValueError) as problem:
            raise ValueError("rect должен быть объектом x,y,w,h") from problem
    if isinstance(value, (list, tuple)) and len(value) == 4:
        value = dict(zip(("x", "y", "w", "h"), value))
    if not isinstance(value, dict):
        raise ValueError("rect должен быть объектом x,y,w,h")
    try:
        rect = {key: float(value[key]) for key in ("x", "y", "w", "h")}
    except (KeyError, TypeError, ValueError) as problem:
        raise ValueError("rect должен содержать числа x,y,w,h") from problem
    if not all(math.isfinite(number) for number in rect.values()):
        raise ValueError("rect содержит нечисловое значение")
    if rect["w"] <= 0 or rect["h"] <= 0:
        raise ValueError("rect: ширина и высота должны быть больше нуля")
    if rect["x"] < 0 or rect["y"] < 0 or rect["x"] + rect["w"] > 1.0001 \
            or rect["y"] + rect["h"] > 1.0001:
        raise ValueError("rect должен лежать в долях [0..1] исходного фото")
    return json.dumps({key: round(rect[key], 4) for key in ("x", "y", "w", "h")},
                      ensure_ascii=False, separators=(",", ":"))


def normalize_orientation(value):
    """0/90/180/270 по часовой; пусто — старый JSON без orientation."""
    if value in (None, ""):
        return None
    try:
        angle = int(value) % 360
    except (TypeError, ValueError) as problem:
        raise ValueError("orientation должна быть 0, 90, 180 или 270") from problem
    if angle not in (0, 90, 180, 270):
        raise ValueError("orientation должна быть 0, 90, 180 или 270")
    return angle


def _items_from_data(data):
    """Строки из списка, файла листа, строки или общего файла прогресса."""
    rows = []
    if isinstance(data, list):
        rows.extend(data)
    elif isinstance(data, dict):
        if isinstance(data.get("sheets"), dict):
            for photo, sheet in data["sheets"].items():
                if not isinstance(sheet, dict):
                    continue
                for raw in sheet.get("rows") or []:
                    if not isinstance(raw, dict):
                        continue
                    row = dict(raw)
                    if not row.get("photo"):
                        row["photo"] = photo
                    if row.get("orientation") is None and sheet.get("orientation") is not None:
                        row["orientation"] = sheet.get("orientation")
                    if not row.get("status") and sheet.get("status"):
                        row["status"] = sheet.get("status")
                    if not row.get("date") and sheet.get("doneAt"):
                        row["date"] = sheet.get("doneAt")
                    rows.append(row)
        elif isinstance(data.get("rows"), list):
            for raw in data["rows"]:
                if not isinstance(raw, dict):
                    continue
                row = dict(raw)
                if not row.get("photo"):
                    row["photo"] = data.get("photo")
                if row.get("orientation") is None and data.get("orientation") is not None:
                    row["orientation"] = data.get("orientation")
                if not row.get("status") and data.get("status"):
                    row["status"] = data.get("status")
                if not row.get("date") and data.get("date"):
                    row["date"] = data.get("date")
                rows.append(row)
        elif data.get("photo"):
            rows.append(data)
    items = []
    for raw in rows:
        if not isinstance(raw, dict):
            continue
        item = {name: clean(raw.get(name))
                for name in ("photo", "field", "value", "note", "status", "date")}
        item["rect"] = normalize_rect(raw.get("rect"))
        item["orientation"] = normalize_orientation(raw.get("orientation"))
        if any(item.values()):
            items.append(item)
    return items


def load_items(path):
    with Path(path).open(encoding="utf-8") as handle:
        data = json.load(handle)
    return _items_from_data(data)


def _merge_items(items):
    """Убрать точные повторы строк (например, из двух файлов одного листа)."""
    seen = set()
    merged = []
    for item in items:
        key = (item.get("photo"), item.get("field"), item.get("value"),
               item.get("note"), item.get("rect"), item.get("orientation"))
        if key in seen:
            continue
        seen.add(key)
        merged.append(item)
    return merged


def collect_files(sources):
    """Путь, папка (все *.json) или несколько путей → список файлов."""
    values = list(sources) if isinstance(sources, (list, tuple, set)) else [sources]
    files = []
    seen = set()
    missing = []
    for source in values:
        path = Path(source)
        if path.is_dir():
            candidates = sorted(path.glob("*.json"))
        elif path.is_file():
            candidates = [path]
        else:
            candidates = []
            missing.append(path)
        for candidate in candidates:
            key = str(candidate.resolve())
            if key not in seen:
                seen.add(key)
                files.append(candidate)
    return files, missing


def load_items_from_files(files):
    items = []
    for path in files:
        items.extend(load_items(path))
    return _merge_items(items)


def fill_workbook(form_path, items):
    """Вписать поле, значение и примечание в лист «Эталон»; вернуть счётчики.

    Строки одного фото переносятся по порядку: так сохраняются повторяющиеся
    поля («АД» несколько раз). Для фото из JSON его блок в книге заменяется.
    """
    target = Path(form_path)
    workbook = load_workbook(target)
    if SHEET not in workbook.sheetnames:
        raise ValueError("в книге нет листа «Эталон»")
    sheet = workbook[SHEET]
    for column, title in ((5, "rect"), (6, "orientation")):
        if not clean(sheet.cell(row=1, column=column).value):
            sheet.cell(row=1, column=column, value=title)
    rows_by_photo = {}
    for row in range(2, sheet.max_row + 1):
        photo = clean(sheet.cell(row=row, column=1).value)
        if photo:
            rows_by_photo.setdefault(photo, []).append(row)

    by_photo = {}
    skipped = 0
    for item in items:
        if not item["photo"] or not item["field"]:
            skipped += 1
            continue
        by_photo.setdefault(item["photo"], []).append(item)

    filled = appended = 0
    for photo, photo_items in by_photo.items():
        photo_rows = rows_by_photo.setdefault(photo, [])
        while len(photo_rows) < len(photo_items):
            row = sheet.max_row + 1
            sheet.cell(row=row, column=1, value=photo)
            sheet.cell(row=row, column=3).fill = VALUE_FILL
            photo_rows.append(row)
            appended += 1
        for row in photo_rows:
            for column in (2, 3, 4, 5, 6):
                sheet.cell(row=row, column=column).value = None
        for row, item in zip(photo_rows, photo_items):
            sheet.cell(row=row, column=2, value=item["field"])
            sheet.cell(row=row, column=3, value=item["value"] or None)
            sheet.cell(row=row, column=4, value=item["note"] or None)
            sheet.cell(row=row, column=5, value=normalize_rect(item.get("rect")) or None)
            sheet.cell(row=row, column=6,
                       value=normalize_orientation(item.get("orientation")))
            filled += 1

    sheet.auto_filter.ref = "A1:F%d" % sheet.max_row
    if filled:
        workbook.save(target)
    workbook.close()
    return {"filled": filled, "appended": appended, "skipped": skipped,
            "json_rows": len(items)}


def read_reference_rows(form_path):
    workbook = load_workbook(Path(form_path), read_only=True, data_only=True)
    try:
        if SHEET not in workbook.sheetnames:
            raise ValueError("в книге нет листа «Эталон»")
        rows = []
        for number, row in enumerate(workbook[SHEET].iter_rows(min_row=2, values_only=True), 2):
            photo = clean(row[0] if len(row) > 0 else "")
            field = clean(row[1] if len(row) > 1 else "")
            value = clean(row[2] if len(row) > 2 else "")
            note = clean(row[3] if len(row) > 3 else "")
            rect = clean(row[4] if len(row) > 4 else "")
            orientation = clean(row[5] if len(row) > 5 else "")
            if photo:
                rows.append({"row": number, "photo": photo, "field": field,
                             "value": value, "note": note,
                             "rect": rect, "orientation": orientation})
        return rows
    finally:
        workbook.close()


def reference_numbers(rows):
    """Уникальные нормализованные числа эталона по фото."""
    result = {}
    rows_with_number = 0
    rows_with_field = 0
    for row in rows:
        if row["field"]:
            rows_with_field += 1
        if not row["field"] or not row["value"]:
            continue
        numbers = extract_numbers(row["value"])
        if not numbers:
            continue
        rows_with_number += 1
        result.setdefault(row["photo"], set()).update(numbers)
    return result, rows_with_field, rows_with_number


def load_vlm_rounds(raw_dir, photo):
    """Сырые ответы VLM по фото; только счётчики чисел пойдут в отчёт."""
    suffix = photo.rsplit("_", 1)[-1]
    folder = Path(raw_dir)
    files = []
    for path in folder.glob("photo_%s_round*.txt" % suffix):
        match = re.search(r"round(\d+)", path.stem)
        if match:
            files.append((int(match.group(1)), path))
    files.sort()
    rounds = []
    for number, path in files:
        text = path.read_text(encoding="utf-8")
        rounds.append({"round": number, "numbers": set(extract_numbers(text, strip_lists=True))})
    return rounds


def _metric(reference, observed):
    matched = len(reference & observed)
    return {
        "matched": matched,
        "reference": len(reference),
        "observed": len(observed),
        "missing": len(reference - observed),
        "extra": len(observed - reference),
        "recall": matched / len(reference) if reference else None,
        "precision": matched / len(observed) if observed else None,
        "exact": reference == observed,
    }


def compute_accuracy(reference_by_photo, raw_dir, photo_ids):
    """Сравнение по уникальным числам в пределах фото; порядок и повторы не важны."""
    photos = {}
    rounds_overall = {}
    for photo in sorted(photo_ids):
        reference = set(reference_by_photo.get(photo, set()))
        rounds = []
        for item in load_vlm_rounds(raw_dir, photo):
            metric = _metric(reference, item["numbers"])
            metric["round"] = item["round"]
            rounds.append(metric)
            bucket = rounds_overall.setdefault(item["round"], {
                "matched": 0, "reference": 0, "observed": 0, "missing": 0,
                "extra": 0, "photos": 0, "exact": 0,
            })
            bucket["matched"] += metric["matched"]
            bucket["reference"] += metric["reference"]
            bucket["observed"] += metric["observed"]
            bucket["missing"] += metric["missing"]
            bucket["extra"] += metric["extra"]
            bucket["photos"] += 1
            bucket["exact"] += 1 if metric["exact"] else 0
        photos[photo] = {"reference": len(reference), "rounds": rounds}
    for bucket in rounds_overall.values():
        bucket["recall"] = (bucket["matched"] / bucket["reference"]
                            if bucket["reference"] else None)
        bucket["precision"] = (bucket["matched"] / bucket["observed"]
                               if bucket["observed"] else None)
    return {"photos": photos, "overall": rounds_overall}


def _ratio(value):
    return "—" if value is None else ("%.3f" % value).replace(".", ",")


def markdown_report(reference_by_photo, rows_with_field, rows_with_number, accuracy,
                    json_rows, model=MODEL):
    lines = [
        "# Точность видящей модели по ручному эталону — 20.12.2026",
        "",
        "Собрано: %s. Модель: `%s`; сырые ответы — `tests/corpus_local/vision-stage0/run/` "
        "(вне git), два прохода этапа 0." % (
            datetime.now().strftime("%d.%m.%Y %H:%M"), model),
        "",
        "## Что заполнено",
        "",
        "| Показатель | Число |",
        "|---|---:|",
        "| Строк в JSON | %d |" % json_rows,
        "| Строк с полем в книге | %d |" % rows_with_field,
        "| Строк с числом | %d |" % rows_with_number,
        "| Фото с числовым эталоном | %d |" % len(reference_by_photo),
        "| Уникальных эталонных чисел (по фото) | %d |" % sum(
            len(numbers) for numbers in reference_by_photo.values()),
        "",
        "## Как считалось",
        "",
        "* Одна строка эталона — одно поле; из «Значения» берутся все числа, "
        "включая дробь `150/44` и дату. Нормализация — как в этапе 0: "
        "`3 200,40` и `3200.40` — одно число, запятая или точка — десятичный знак.",
        "* Сравнение — по уникальным нормализованным числам **в пределах фото**; "
        "порядок и повторы не учитываются. Это совпадение по числам, а не по полям.",
        "* «Полнота» — доля эталонных чисел, найденных моделью. "
        "«Точность прочитанного» — доля верных среди уникальных чисел модели. "
        "«Лишние» — числа модели, которых нет в эталоне.",
        "* В отчёт не попадают значения, названия полей, примечания и имена.",
        "",
        "## Итог по проходам",
        "",
        "| Проход | Фото | Совпало | Эталонных чисел | Лишних | Пропущено | Полнота | "
        "Точность прочитанного | Полное совпадение |",
        "|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for number in sorted(accuracy["overall"]):
        bucket = accuracy["overall"][number]
        lines.append("| %d | %d | %d | %d | %d | %d | %s | %s | %d |" % (
            number, bucket["photos"], bucket["matched"], bucket["reference"],
            bucket["extra"], bucket["missing"], _ratio(bucket["recall"]),
            _ratio(bucket["precision"]), bucket["exact"]))
    lines += [
        "",
        "## По фото",
        "",
        "| Фото | Эталонных чисел | Проход | Совпало | Лишних | Пропущено | Полнота | "
        "Точность прочитанного |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for photo in sorted(accuracy["photos"]):
        item = accuracy["photos"][photo]
        if not item["rounds"]:
            lines.append("| %s | %d | — | — | — | — | — | — |" % (
                photo, item["reference"]))
            continue
        for metric in item["rounds"]:
            lines.append("| %s | %d | %d | %d | %d | %d | %s | %s |" % (
                photo, item["reference"], metric["round"], metric["matched"],
                metric["extra"], metric["missing"], _ratio(metric["recall"]),
                _ratio(metric["precision"])))
    lines += [
        "",
        "## Границы",
        "",
        "* Набор мал (5 фото) и не заменяет проверку на других документах.",
        "* Сравниваются числа, а не привязка числа к полю; повторы и порядок не учитываются.",
        "* В эталоне «не видно» не считается числом; такие строки в расчёт не входят.",
        "* Сырые ответы VLM остаются локально и в git не коммитятся.",
        "",
    ]
    return "\n".join(lines)


def write_report(report_path, reference_by_photo, rows_with_field, rows_with_number,
                 accuracy, json_rows, model=MODEL):
    target = Path(report_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(markdown_report(reference_by_photo, rows_with_field,
                                      rows_with_number, accuracy, json_rows,
                                      model=model), encoding="utf-8")
    return target


def apply_reference(json_path, form_path=FORM, raw_dir=RAW_DIR, report_path=REPORT,
                    model=MODEL):
    """Заполнить книгу и, если есть числа и ответы VLM, собрать отчёт.

    json_path — файл, папка с *.json или несколько файлов/папок.
    """
    files, missing = collect_files(json_path)
    if missing:
        return {"status": "unfilled",
                "message": "эталон не заполнен: нет JSON %s" % ", ".join(str(item) for item in missing)}
    if not files:
        return {"status": "unfilled",
                "message": "эталон не заполнен: нет JSON (папка пуста или не найдена)"}
    try:
        items = load_items_from_files(files)
    except (OSError, ValueError, json.JSONDecodeError) as problem:
        return {"status": "error", "message": "JSON не прочитан: %s" % problem}
    if not items:
        return {"status": "unfilled", "message": "эталон не заполнен: JSON пуст"}

    fill = fill_workbook(form_path, items)
    rows = read_reference_rows(form_path)
    reference_by_photo, rows_with_field, rows_with_number = reference_numbers(rows)
    if not reference_by_photo:
        return {"status": "unfilled",
                "message": "эталон не заполнен: в JSON нет чисел", "fill": fill}
    accuracy = compute_accuracy(reference_by_photo, raw_dir, set(reference_by_photo))
    if not accuracy["overall"]:
        return {"status": "no_vlm",
                "message": "эталон заполнен, но сырых ответов VLM нет", "fill": fill}
    target = write_report(report_path, reference_by_photo, rows_with_field,
                          rows_with_number, accuracy, fill["json_rows"], model=model)
    return {"status": "ok", "fill": fill, "accuracy": accuracy, "report": target}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("json_path", nargs="+",
                        help="JSON, папка vision-reference-done или несколько файлов/папок")
    parser.add_argument("--form", default=str(FORM))
    parser.add_argument("--raw-dir", default=str(RAW_DIR))
    parser.add_argument("--report", default=str(REPORT))
    parser.add_argument("--model", default=MODEL)
    args = parser.parse_args()
    result = apply_reference(args.json_path, form_path=args.form, raw_dir=args.raw_dir,
                             report_path=args.report, model=args.model)
    print(result.get("message") or "готово: %s" % result.get("report", ""))
    if result["status"] == "ok":
        print("Заполнено строк: %d; отчёт: %s" % (
            result["fill"]["filled"], result["report"]))
        return 0
    return 1 if result["status"] == "error" else 2


if __name__ == "__main__":
    raise SystemExit(main())
