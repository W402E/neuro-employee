# -*- coding: utf-8 -*-
r"""Замер по вырезам эталона: qwen2.5vl:3b / gemma3:4b + Tesseract.

Вход — ручной эталон (rect, orientation, value, note) и фото; по умолчанию
photo_06, но эталон, фото и папку результата можно задать явно. Для каждой строки
делается вырез по rect с поворотом orientation. Модель и промпт можно задать явно;
сырые ответы лежат отдельно по варианту. Смысловой контекст листка передаётся
всегда; если его нет, скрипт печатает предупреждение «Контекст не задан: есть ли
контекст для этого документа?». Вырезы и сырые ответы остаются в
`tests/corpus_local/` (вне git). В stdout и итоговую сводку идут только
идентификаторы, счётчики и доли; значения, поля и примечания не печатаются.

Запуск:
    .venv\Scripts\python.exe tools\vision_crops.py --limit 2
    .venv\Scripts\python.exe tools\vision_crops.py --variant gemma3 --model gemma3:4b
    .venv\Scripts\python.exe tools\vision_crops.py --crops-only --variant demo
"""
from __future__ import annotations

import argparse
import json
import math
import os
import statistics
import subprocess
import sys
import time
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import recognition                      # noqa: E402
import settings                         # noqa: E402
import vision                           # noqa: E402
from tools.vision_reference_apply import extract_numbers  # noqa: E402

REFERENCE = (ROOT / "tests" / "corpus_local" / "vision-reference-done" /
             "vision-reference-done-photo_06.json")
PHOTO = ROOT / "tests" / "corpus_local" / "Photos-1-001" / "IMG_20261104_192209.jpg"
OUT = ROOT / "tests" / "corpus_local" / "vision-crops-2026-12-21"
PROMPT = (
    "Ты — OCR-помощник. На картинке один вырезанный фрагмент документа. "
    "Прочитай только то, что видно в рамке. Если это число, дата, дробь или сумма — "
    "верни только значение. Не перечисляй поля, не поясняй. "
    "Если не видно — верни пустую строку."
)
MARGIN_FRACTION = 0.12
MIN_MARGIN_PX = 8


def rect_to_display(rect, orientation):
    """rect исходного фото → координаты на повёрнутом (читаемом) фото."""
    angle = int(orientation or 0) % 360
    x, y, w, h = (float(rect[key]) for key in ("x", "y", "w", "h"))
    if angle == 90:
        return {"x": y, "y": 1 - (x + w), "w": h, "h": w}
    if angle == 180:
        return {"x": 1 - (x + w), "y": 1 - (y + h), "w": w, "h": h}
    if angle == 270:
        return {"x": 1 - (y + h), "y": x, "w": h, "h": w}
    return {"x": x, "y": y, "w": w, "h": h}


def crop_box(rect, orientation, width, height, margin):
    display = rect_to_display(rect, orientation)
    x0 = display["x"] * width
    y0 = display["y"] * height
    x1 = (display["x"] + display["w"]) * width
    y1 = (display["y"] + display["h"]) * height
    pad_x = max(display["w"] * width * margin, MIN_MARGIN_PX) if margin else 0
    pad_y = max(display["h"] * height * margin, MIN_MARGIN_PX) if margin else 0
    return (max(0, int(math.floor(x0 - pad_x))),
            max(0, int(math.floor(y0 - pad_y))),
            min(width, int(math.ceil(x1 + pad_x))),
            min(height, int(math.ceil(y1 + pad_y))))


def _cache(path):
    if path.exists():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except Exception:      # noqa: BLE001
            return None
    return None


def _read_vlm(crop_path, cache_path, force, prompt, context=None, num_predict=None):
    model = settings.vision_model()
    resolved_prompt = vision.prompt_with_context(prompt, context)
    warning = vision.context_warning(context)
    cached = None if force else _cache(cache_path)
    if (cached and cached.get("status") in ("ok", "empty")
            and cached.get("model") == model
            and cached.get("prompt") == resolved_prompt
            and cached.get("num_predict") == num_predict):
        cached["context_warning"] = warning or None
        return cached
    payload = crop_path.read_bytes()
    started = time.perf_counter()
    result = vision.read_crop(payload, kind="reference_crop", prompt=prompt,
                              context=context, use_cache=True,
                              num_predict=num_predict)
    entry = {
        "status": result.get("status"),
        "error": result.get("error"),
        "seconds": round(time.perf_counter() - started, 3) if not result.get("cached") else 0.0,
        "cached": bool(result.get("cached")),
        "text": result.get("text") or "",
        "model": result.get("model") or "",
        "prompt": resolved_prompt,
        "context": context or None,
        "context_warning": warning or None,
        "num_predict": num_predict,
    }
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    cache_path.write_text(json.dumps(entry, ensure_ascii=False, indent=2),
                          encoding="utf-8")
    return entry


def _read_tess(crop_path, cache_path, force, mode="page"):
    cached = None if force else _cache(cache_path)
    if cached and cached.get("status") == "ok":
        return cached
    started = time.perf_counter()
    try:
        if mode == "digits":
            text = recognition.read_digits(str(crop_path))
        else:
            text = recognition.read_page(str(crop_path))
        entry = {"status": "ok", "error": None,
                 "seconds": round(time.perf_counter() - started, 3), "text": text}
    except Exception as problem:      # noqa: BLE001
        entry = {"status": "error", "error": type(problem).__name__,
                 "seconds": round(time.perf_counter() - started, 3), "text": ""}
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    cache_path.write_text(json.dumps(entry, ensure_ascii=False, indent=2),
                          encoding="utf-8")
    return entry


def sheet_context(rows):
    """Смысловой контекст только из текстовых строк самого листка."""
    labels = []
    for row in rows:
        value = str(row.get("value") or "").strip()
        if not value or any(ch.isdigit() for ch in value):
            continue
        if len(value) > 120:
            continue
        if value not in labels:
            labels.append(value)
    if not labels:
        return ""
    return ("Текст с самого листка: " + "; ".join(labels) + ". "
            "Правила: «/» — разделитель (например, систола/диастола), не ошибка; "
            "в вырезе может быть часть соседнего поля — бери только своё значение; "
            "случайная помарка — не точка и не цифра.")


def _sets(expected_text, observed_text):
    expected = set(extract_numbers(expected_text))
    observed = set(extract_numbers(observed_text, strip_lists=True))
    return expected, observed


def _unique_metric(expected, observed):
    matched = len(expected & observed)
    return {
        "reference": len(expected),
        "observed": len(observed),
        "matched": matched,
        "missing": len(expected - observed),
        "extra": len(observed - expected),
        "recall": matched / len(expected) if expected else None,
        "precision": matched / len(observed) if observed else None,
        "exact": expected == observed,
    }


def make_crops(rows, source, variant, margin, out=None):
    """Сохранить вырезы по rect и вернуть их координаты и размеры."""
    target = out or OUT
    crops_dir = target / ("crops_" + variant)
    crops_dir.mkdir(parents=True, exist_ok=True)
    crops = []
    for number, row in enumerate(rows, 1):
        if not row.get("rect"):
            continue
        angle = int(row.get("orientation") or 0) % 360
        image = source[angle]
        box = crop_box(row["rect"], angle, image.width, image.height, margin)
        if box[0] < box[2] and box[1] < box[3]:
            image.crop(box).save(crops_dir / ("row_%02d.png" % number))
            crops.append({"row": number, "box": box,
                          "size": [box[2] - box[0], box[3] - box[1]]})
    return crops


def measure(rows, crops, variant, force, prompt=PROMPT, context=None,
            num_predict=None, out=None):
    target = out or OUT
    run = target / "run"
    crops_dir = target / ("crops_" + variant)
    rows_by_number = {item["row"]: item for item in crops}
    records = []
    expected_union = set()
    vlm_union = set()
    tess_page_union = set()
    tess_digits_union = set()
    for number, row in enumerate(rows, 1):
        if number not in rows_by_number:
            continue
        item = rows_by_number[number]
        crop_path = crops_dir / ("row_%02d.png" % number)
        vlm = _read_vlm(crop_path, run / ("vlm_%s_row_%02d.json" % (variant, number)),
                        force, prompt, context, num_predict=num_predict)
        tess = _read_tess(crop_path, run / ("tess_%s_row_%02d.json" % (variant, number)),
                          force, mode="page")
        tess_digits = _read_tess(
            crop_path, run / ("tess_digits_%s_row_%02d.json" % (variant, number)),
            force, mode="digits")
        expected, vlm_numbers = _sets(row.get("value"), vlm.get("text"))
        _, tess_numbers = _sets(row.get("value"), tess.get("text"))
        _, tess_digits_numbers = _sets(row.get("value"), tess_digits.get("text"))
        expected_union |= expected
        vlm_union |= vlm_numbers
        tess_page_union |= tess_numbers
        tess_digits_union |= tess_digits_numbers
        record = {
            "row": number,
            "crop": item["size"],
            "vlm_status": vlm.get("status"),
            "tess_status": tess.get("status"),
            "tess_digits_status": tess_digits.get("status"),
            "vlm_seconds": vlm.get("seconds"),
            "tess_seconds": tess.get("seconds"),
            "vlm_cached": bool(vlm.get("cached")),
            "expected_count": len(expected),
            "vlm": {
                "observed": len(vlm_numbers), "matched": len(expected & vlm_numbers),
                "extra": len(vlm_numbers - expected),
                "missing": len(expected - vlm_numbers),
                "exact": bool(expected) and vlm_numbers == expected,
                "disjoint": bool(expected) and not (expected & vlm_numbers),
                "single_other": (bool(expected) and len(vlm_numbers) == 1
                                 and not (expected & vlm_numbers)),
                "no_overlap": bool(expected) and not (expected & vlm_numbers),
            },
            "tess": {
                "observed": len(tess_numbers), "matched": len(expected & tess_numbers),
                "extra": len(tess_numbers - expected),
                "missing": len(expected - tess_numbers),
                "exact": bool(expected) and tess_numbers == expected,
                "no_overlap": bool(expected) and not (expected & tess_numbers),
            },
            "tess_digits": {
                "observed": len(tess_digits_numbers),
                "matched": len(expected & tess_digits_numbers),
                "extra": len(tess_digits_numbers - expected),
                "missing": len(expected - tess_digits_numbers),
                "exact": bool(expected) and tess_digits_numbers == expected,
                "no_overlap": bool(expected)
                and not (expected & tess_digits_numbers),
            },
        }
        records.append(record)
        print("строка %02d: vlm %d/%d, tesseract %d/%d" % (
            number, record["vlm"]["matched"], record["expected_count"],
            record["tess"]["matched"], record["expected_count"]), flush=True)
    unique = {"expected": expected_union, "vlm": vlm_union, "tess": tess_page_union,
              "tess_digits": tess_digits_union}
    return records, {
        "vlm": _unique_metric(unique["expected"], unique["vlm"]),
        "tess": _unique_metric(unique["expected"], unique["tess"]),
        "tess_digits": _unique_metric(unique["expected"], unique["tess_digits"]),
        "reference": len(unique["expected"]),
        "rows": len(records),
    }


def aggregate(records, source_key):
    rows = [item for item in records if item["expected_count"]]
    matched = sum(item[source_key]["matched"] for item in rows)
    expected = sum(item["expected_count"] for item in rows)
    observed = sum(item[source_key]["observed"] for item in rows)
    return {
        "rows": len(rows),
        "matched": matched,
        "reference": expected,
        "observed": observed,
        "missing": expected - matched,
        "extra": observed - matched,
        "recall": matched / expected if expected else None,
        "precision": matched / observed if observed else None,
        "exact_rows": sum(1 for item in rows if item[source_key]["exact"]),
    }


def questions(records):
    vlm = [item["row"] for item in records
           if item["expected_count"] and item["vlm"]["no_overlap"]]
    tess = [item["row"] for item in records
            if item["expected_count"] and item["tess"]["no_overlap"]]
    tess_digits = [item["row"] for item in records
                   if item["expected_count"] and item["tess_digits"]["no_overlap"]]
    both = [item["row"] for item in records
            if item["expected_count"] and item["vlm"]["no_overlap"]
            and item["tess"]["no_overlap"]]
    single = [item["row"] for item in records
              if item["expected_count"] and item["vlm"]["single_other"]]
    return {"vlm_no_overlap": vlm, "tess_no_overlap": tess,
            "tess_digits_no_overlap": tess_digits,
            "both_no_overlap": both, "vlm_single_other": single,
            "union": sorted(set(vlm) | set(tess) | set(tess_digits) | set(single))}


def summary(records, unique):
    return {
        "rows": len(records),
        "rows_with_reference_numbers": sum(1 for item in records if item["expected_count"]),
        "vlm": {"rows": aggregate(records, "vlm"), "unique": unique["vlm"]},
        "tess": {"rows": aggregate(records, "tess"), "unique": unique["tess"]},
        "tess_digits": {"rows": aggregate(records, "tess_digits"),
                        "unique": unique["tess_digits"]},
        "unique_reference": unique["reference"],
        "exact_rows": {
            "vlm": sum(1 for item in records if item["vlm"]["exact"]),
            "tess": sum(1 for item in records if item["tess"]["exact"]),
            "tess_digits": sum(1 for item in records
                              if item["tess_digits"]["exact"]),
        },
        "vlm_statuses": {status: sum(1 for item in records if item["vlm_status"] == status)
                         for status in {item["vlm_status"] for item in records}},
        "tess_statuses": {status: sum(1 for item in records if item["tess_status"] == status)
                          for status in {item["tess_status"] for item in records}},
        "tess_digits_statuses": {
            status: sum(1 for item in records if item["tess_digits_status"] == status)
            for status in {item["tess_digits_status"] for item in records}},
        "vlm_median_seconds": statistics.median(
            [item["vlm_seconds"] for item in records if item["vlm_seconds"] is not None]
        ) if any(item["vlm_seconds"] is not None for item in records) else None,
        "questions": questions(records),
        "row_records": records,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference", default=str(REFERENCE))
    parser.add_argument("--photo", default=str(PHOTO))
    parser.add_argument("--out", default=str(OUT))
    parser.add_argument("--margin", type=float, default=MARGIN_FRACTION)
    parser.add_argument("--variant", default="margin",
                        help="имя варианта: margin, tight, gemma3, consensus_qwen…")
    parser.add_argument("--model", default="",
                        help="модель Ollama; иначе VISION_MODEL/умолчание")
    parser.add_argument("--prompt", default="", help="текст промпта; иначе базовый")
    parser.add_argument("--prompt-file", default="", help="файл с текстом промпта")
    parser.add_argument("--sheet-context", action="store_true",
                        help="добавить контекст и правила из текстовых строк листка")
    parser.add_argument("--num-predict", type=int, default=0,
                        help="лимит токенов ответа; 0 — штатный 192")
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--crops-only", action="store_true",
                        help="только сохранить вырезы, без вызова модели")
    parser.add_argument("--stop", action="store_true",
                        help="выгрузить модель через ollama stop после прогона")
    args = parser.parse_args()
    if args.model:
        os.environ["VISION_MODEL"] = args.model
    prompt = args.prompt.strip()
    if args.prompt_file:
        prompt = Path(args.prompt_file).read_text(encoding="utf-8").strip()
    prompt = prompt or PROMPT
    rows = json.loads(Path(args.reference).read_text(encoding="utf-8"))
    context = None
    if args.sheet_context:
        meaning = sheet_context(rows)
        if meaning:
            context = {"meaning": meaning}
    limit = len(rows) if not args.limit else min(args.limit, len(rows))
    selected = rows[:limit]
    photo = Path(args.photo)
    target = Path(args.out)
    source = Image.open(photo).convert("RGB")
    oriented = {}
    for row in selected:
        angle = int(row.get("orientation") or 0) % 360
        if angle not in oriented:
            oriented[angle] = source.rotate(-angle, expand=True) if angle else source.copy()
    target.mkdir(parents=True, exist_ok=True)
    crops = make_crops(selected, oriented, args.variant, args.margin, target)
    print("эталон: строк %d; фото: %dx%d; вырезов %d" % (
        len(rows), source.width, source.height, len(crops)))
    print("запас: %d%%; минимум %d px" % (round(args.margin * 100), MIN_MARGIN_PX))
    print("контекст листка:", "да" if context else "нет")
    if not context:
        print(vision.CONTEXT_WARNING)
    if crops:
        print("размеры вырезов: %dx%d … %dx%d" % (
            min(item["size"][0] for item in crops), min(item["size"][1] for item in crops),
            max(item["size"][0] for item in crops), max(item["size"][1] for item in crops)))
    if args.crops_only:
        print("вырезы сохранены; модель не вызывалась")
        return 0
    vision.clear_cache()
    vision._reset_state()
    print("прогрев модели…")
    warm = vision.warm_up()
    print("прогрев:", warm.get("status"), "секунд:", round(warm.get("seconds") or 0, 2))
    records, unique = measure(selected, crops, args.variant, args.force,
                              prompt=prompt, context=context,
                              num_predict=args.num_predict or None, out=target)
    data = summary(records, unique)
    data["variant"] = args.variant
    data["margin"] = args.margin
    data["model"] = settings.vision_model()
    data["reference"] = str(Path(args.reference))
    data["photo"] = str(photo)
    data["prompt"] = prompt
    data["sheet_context"] = bool(context)
    data["context"] = context or None
    data["context_warning"] = vision.context_warning(context) or None
    data["num_predict"] = args.num_predict or None
    (target / ("summary_%s.json" % args.variant)).write_text(
        json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({key: data[key] for key in
                      ("rows", "rows_with_reference_numbers", "exact_rows",
                       "vlm_statuses", "tess_statuses", "tess_digits_statuses",
                       "questions")}, ensure_ascii=False))
    print("vlm rows:", json.dumps(data["vlm"]["rows"], ensure_ascii=False))
    print("tess rows:", json.dumps(data["tess"]["rows"], ensure_ascii=False))
    print("tess digits:", json.dumps(data["tess_digits"]["rows"], ensure_ascii=False))
    if args.stop:
        model = settings.vision_model()
        subprocess.run(["ollama", "stop", model], capture_output=True,
                       text=True, timeout=60)
        print("модель выгружена:", model, flush=True)
    return 0


if __name__ == "__main__":
    main()
