# -*- coding: utf-8 -*-
r"""Замер видящей модели на ЦЕЛОЙ странице photo_06 и разбор структуры таблицы.

Один вызов — одна страница, локальная Ollama `/api/chat`, `temperature=0`.
Два промпта: JSON по строкам таблицы и построчный список чисел. Смысловой
контекст собирается из текстовых строк самого листка и передаётся модели.
Сырой ответ и сводка остаются в `tests/corpus_local/` (вне git); в stdout и
отчёт идут только идентификаторы, счётчики, доли и время. Значения, названия
полей и примечания не печатаются.

Запуск:
    .venv\Scripts\python.exe tools\vision_wholepage.py --model qwen2.5vl:3b --stop
    .venv\Scripts\python.exe tools\vision_wholepage.py --model gemma3:4b --stop
"""
from __future__ import annotations

import argparse
import io
import json
import os
import re
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import settings                         # noqa: E402
import vision                           # noqa: E402
from tools.vision_crops import rect_to_display, sheet_context  # noqa: E402

REFERENCE = (ROOT / "tests" / "corpus_local" / "vision-reference-done" /
             "vision-reference-done-photo_06.json")
PHOTO = ROOT / "tests" / "corpus_local" / "Photos-1-001" / "IMG_20261104_192209.jpg"
OUT = ROOT / "tests" / "corpus_local" / "vision-monitor-2026-12-23"
PROMPTS = {
    "json": (
        "Ты — OCR-помощник. На фото дневник самоконтроля артериального давления. "
        "Прочитай таблицу целиком, строки — по датам: дата, утро АД, утро ЧСС, "
        "вечер АД, вечер ЧСС. Столбец даты может быть пустым: не переноси в него "
        "числовые значения и не сдвигай столбцы. АД записывай как "
        "«систола/диастола», ЧСС — числом. Пустые поля — null. Верни только "
        "JSON-массив объектов с ключами date, morning_ad, morning_hr, evening_ad, "
        "evening_hr. Без пояснений и markdown."
    ),
    "lines": (
        "Ты — OCR-помощник. На фото дневник самоконтроля артериального давления. "
        "Прочитай все числа построчно. Каждая строка: утро АД | утро ЧСС | вечер АД | "
        "вечер ЧСС. АД — систола/диастола, ЧСС — число. Если вечерних значений нет — "
        "оставь пустые поля. Только строки таблицы, без заголовка, дат и пояснений."
    ),
}
ALIASES = {
    "morning_ad": ("morning_ad", "утро_ад", "ad_morning", "am_ad"),
    "morning_hr": ("morning_hr", "утро_чсс", "hr_morning", "am_hr"),
    "evening_ad": ("evening_ad", "вечер_ад", "ad_evening", "pm_ad"),
    "evening_hr": ("evening_hr", "вечер_чсс", "hr_evening", "pm_hr"),
}
GROUP_NAMES = ("morning_ad", "morning_hr", "evening_ad", "evening_hr")
NUMBER_RE = re.compile(r"\d+(?:[.,]\d+)?")


def _numbers(text):
    return [number for number in
            (vision.parse_number(token) for token in NUMBER_RE.findall(str(text or "")))
            if number is not None]


def _cell_numbers(text):
    return set(_numbers(text))


def _normalize_key(key):
    value = str(key or "").strip().lower().replace("ё", "е")
    value = re.sub(r"[^0-9a-zа-я]+", "_", value, flags=re.UNICODE)
    return value.strip("_")


def _display_y(row):
    """Верх строки на читаемой странице; без rect — порядок как есть."""
    if not row.get("rect"):
        return 0.0
    try:
        display = rect_to_display(row["rect"], int(row.get("orientation") or 0))
        return float(display.get("y", 0.0))
    except (KeyError, TypeError, ValueError):
        return 0.0


def reference_groups(rows):
    """Числовые поля эталона → четыре группы, внутри группы — сверху вниз."""
    numeric = [row for row in rows if _numbers(row.get("value"))]
    if not numeric:
        raise ValueError("в эталоне нет числовых строк")
    groups = []
    run = []
    run_kind = None
    for row in numeric:
        kind = "/" in str(row.get("value") or "")
        if run_kind is None or kind == run_kind:
            run.append(row)
        else:
            groups.append(run)
            run = [row]
        run_kind = kind
    groups.append(run)
    if len(groups) != 4:
        raise ValueError("ожидалось 4 группы числовых полей, найдено %d" % len(groups))
    ordered = [sorted(group, key=_display_y) for group in groups]
    return {name: [row.get("value") for row in group]
            for name, group in zip(GROUP_NAMES, ordered)}


def _json_object(text):
    raw = str(text or "").strip()
    raw = raw.replace("```json", "").replace("```", "")
    starts = [raw.find("[")] if "[" in raw else []
    if "{" in raw:
        starts.append(raw.find("{"))
    if not starts:
        return None
    start = min(starts)
    try:
        data, _ = json.JSONDecoder().raw_decode(raw[start:])
    except (TypeError, ValueError):
        return None
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        for key in ("rows", "table", "data"):
            if isinstance(data.get(key), list):
                return data[key]
        return [data]
    return None


def _field_value(row, name):
    normalized = {_normalize_key(key): value for key, value in row.items()}
    for alias in ALIASES.get(name, ()):  # aliases already normalized below
        value = normalized.get(_normalize_key(alias))
        if value is not None:
            return str(value)
    return ""


def parse_json_rows(text):
    """JSON-массив строк таблицы → список из 4 значений на строку."""
    data = _json_object(text)
    if not isinstance(data, list):
        return []
    rows = []
    for item in data:
        if not isinstance(item, dict):
            continue
        values = [_field_value(item, name) for name in GROUP_NAMES]
        if any(_numbers(value) for value in values):
            rows.append(values)
    return rows


def _split_fields(line):
    value = line.strip().strip("`").strip()
    if not value:
        return None
    if "|" in value:
        fields = value.split("|")
    elif ";" in value:
        fields = value.split(";")
    elif "\t" in value:
        fields = value.split("\t")
    else:
        fields = re.findall(
            r"\d+(?:[.,]\d+)?/\d+(?:[.,]\d+)?|\d+(?:[.,]\d+)?", value)
        if len(fields) < 2:
            return None
    fields = [re.sub(r"^\s*(?:[-*]|\d+[.)])\s+", "", field).strip()
              for field in fields]
    if len(fields) >= 5 and (
            not fields[0] or
            re.fullmatch(r"\d{1,2}[./-]\d{1,2}(?:[./-]\d{2,4})?", fields[0])):
        fields = fields[1:]
    if len(fields) < 2 or not any(_numbers(field) for field in fields):
        return None
    return (fields + ["", "", "", ""])[:4]


def parse_lines(text):
    """Строки «утро АД | утро ЧСС | вечер АД | вечер ЧСС» → список строк."""
    rows = []
    for line in str(text or "").splitlines():
        fields = _split_fields(line)
        if fields:
            rows.append(fields)
    return rows


def _predicted_groups(rows, ref_groups):
    """Взять первые N строк для каждой группы по длине эталонной группы."""
    result = {}
    for name in GROUP_NAMES:
        count = len(ref_groups[name])
        result[name] = [
            (rows[index][GROUP_NAMES.index(name)] if index < len(rows) else "")
            for index in range(count)
        ]
    return result


def _unique_metric(expected, observed):
    matched = len(expected & observed)
    return {
        "matched": matched,
        "reference": len(expected),
        "observed": len(observed),
        "recall": matched / len(expected) if expected else None,
        "precision": matched / len(observed) if observed else None,
    }


def score(rows, text, style):
    """Сравнить ответ модели с эталоном по строкам и по уникальным числам."""
    ref_groups = reference_groups(rows)
    predicted = parse_json_rows(text) if style == "json" else parse_lines(text)
    groups = _predicted_groups(predicted, ref_groups)
    correct = 0
    total = 0
    predicted_cells = 0
    for name in GROUP_NAMES:
        for expected, observed in zip(ref_groups[name], groups[name]):
            total += 1
            if observed and _numbers(observed):
                predicted_cells += 1
            if _cell_numbers(expected) == _cell_numbers(observed):
                correct += 1
    expected_union = set()
    observed_union = set()
    for name in GROUP_NAMES:
        for value in ref_groups[name]:
            expected_union |= _cell_numbers(value)
        for value in groups[name]:
            observed_union |= _cell_numbers(value)
    unique = _unique_metric(expected_union, observed_union)
    return {
        "style": style,
        "parse_ok": bool(predicted),
        "parsed_rows": len(predicted),
        "numeric_rows": total,
        "fully_correct_rows": correct,
        "predicted_cells": predicted_cells,
        "coverage": predicted_cells / total if total else None,
        "unique_matched": unique["matched"],
        "unique_reference": unique["reference"],
        "unique_observed": unique["observed"],
        "recall": unique["recall"],
        "precision": unique["precision"],
        "error": (1.0 - unique["precision"]) if unique["precision"] is not None else None,
    }


def image_payload(path, orientation, max_side=0):
    image = Image.open(path).convert("RGB")
    angle = int(orientation or 0) % 360
    if angle:
        image = image.rotate(-angle, expand=True)
    if max_side:
        image.thumbnail((int(max_side), int(max_side)))
    buffer = io.BytesIO()
    image.save(buffer, format="JPEG", quality=90)
    return buffer.getvalue(), image.size


def _slug(value):
    return re.sub(r"[^0-9a-zA-Zа-яА-Я]+", "_", str(value)).strip("_")


def _summary(rows, model, style, prompt, context, result, seconds, image_size,
             max_side, num_predict, timeout):
    metrics = score(rows, result.get("text") or "", style)
    return {
        "date": datetime.now().isoformat(timespec="seconds"),
        "model": model,
        "prompt_id": style,
        "prompt": prompt,
        "context": context,
        "photo": "photo_06",
        "reference_rows": len(rows),
        "numeric_rows": sum(1 for row in rows if _numbers(row.get("value"))),
        "image_size": list(image_size),
        "max_side": max_side,
        "num_predict": num_predict,
        "timeout": timeout,
        "call_seconds": round(seconds, 3),
        "status": result.get("status"),
        "error": result.get("error"),
        "metrics": metrics,
        "raw_chars": len(result.get("text") or ""),
        "raw_path": "",
        "note": "целая страница; контекст листка; значения не публикуются",
    }


def run(model, styles, reference=REFERENCE, photo=PHOTO, out=OUT,
        max_side=0, stop=False, num_predict=1024, timeout=300):
    rows = json.loads(Path(reference).read_text(encoding="utf-8"))
    orientation = int(rows[0].get("orientation") or 0) if rows else 0
    context_text = sheet_context(rows)
    context = {"meaning": context_text} if context_text else None
    payload, image_size = image_payload(photo, orientation, max_side=max_side)
    target = Path(out)
    target.mkdir(parents=True, exist_ok=True)
    (target / "run").mkdir(parents=True, exist_ok=True)
    if model:
        os.environ["VISION_MODEL"] = model
    model_name = settings.vision_model()
    prefix = _slug(model_name)
    results = []
    vision.clear_cache()
    for style in styles:
        prompt = PROMPTS[style]
        vision.clear_cache()
        vision._reset_state()
        started = time.perf_counter()
        result = vision.read_crop(payload, kind="wholepage_%s" % style,
                                  prompt=prompt, context=context,
                                  use_cache=False, num_predict=num_predict,
                                  timeout=timeout)
        seconds = time.perf_counter() - started
        raw_name = "wholepage_%s_%s.json" % (prefix, style)
        (target / "run" / raw_name).write_text(json.dumps({
            "model": model_name,
            "style": style,
            "prompt": prompt,
            "context": context,
            "status": result.get("status"),
            "error": result.get("error"),
            "seconds": round(seconds, 3),
            "text": result.get("text") or "",
        }, ensure_ascii=False, indent=2), encoding="utf-8")
        summary = _summary(rows, model_name, style, prompt, context, result,
                           seconds, image_size, max_side, num_predict, timeout)
        summary["raw_path"] = str(target / "run" / raw_name)
        results.append(summary)
        (target / ("summary_%s_%s.json" % (prefix, style))).write_text(
            json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
        print("%s %s: статус %s; строк верно %d/%d; уникальных %d/%d; "
              "точность %s; время %.1f с" % (
                  model_name, style, summary["status"],
                  summary["metrics"]["fully_correct_rows"],
                  summary["metrics"]["numeric_rows"],
                  summary["metrics"]["unique_matched"],
                  summary["metrics"]["unique_reference"],
                  "—" if summary["metrics"]["precision"] is None else
                  ("%.3f" % summary["metrics"]["precision"]),
                  seconds), flush=True)
    if stop:
        subprocess.run(["ollama", "stop", model_name], capture_output=True,
                       text=True, timeout=60)
        print("модель выгружена:", model_name, flush=True)
    return results


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", default="",
                        help="модель Ollama; иначе VISION_MODEL/умолчание")
    parser.add_argument("--styles", default="json,lines",
                        help="через запятую: json, lines")
    parser.add_argument("--reference", default=str(REFERENCE))
    parser.add_argument("--photo", default=str(PHOTO))
    parser.add_argument("--out", default=str(OUT))
    parser.add_argument("--max-side", type=int, default=0,
                        help="ограничить сторону изображения; 0 — как есть")
    parser.add_argument("--num-predict", type=int, default=1024,
                        help="лимит токенов ответа (целая страница длиннее выреза)")
    parser.add_argument("--timeout", type=int, default=300,
                        help="таймаут одного вызова, секунд")
    parser.add_argument("--stop", action="store_true",
                        help="выгрузить модель через ollama stop после прогона")
    args = parser.parse_args(argv)
    styles = [item.strip() for item in args.styles.split(",") if item.strip()]
    unknown = [item for item in styles if item not in PROMPTS]
    if unknown:
        parser.error("неизвестный стиль: %s" % ", ".join(unknown))
    run(args.model, styles, reference=args.reference, photo=args.photo,
        out=args.out, max_side=args.max_side, stop=args.stop,
        num_predict=args.num_predict, timeout=args.timeout)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
