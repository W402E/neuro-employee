# -*- coding: utf-8 -*-
"""OCR-замер на сканах и фото корпуса: качество текста, полей и время.

Запуск из корня проекта:
    .venv\\Scripts\\python.exe tools\\ocr_benchmark.py --json docs\\evidence\\ocr-before.json

Скрипт не меняет базу знаний и не выводит сырой текст документов. Для локальных
фото сохраняются только время и число знаков, без имён файлов и содержимого.
"""
from __future__ import annotations

import argparse
import json
import re
import statistics
import subprocess
import sys
import time
import unicodedata
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import doc_fields                        # noqa: E402
import recognition                       # noqa: E402
from tools import make_corpus, metrics   # noqa: E402

CORPUS = ROOT / "tests" / "corpus"
LOCAL_PHOTOS = ROOT / "tests" / "corpus_local" / "Photos-1-001"
GROUPS = ("scan", "photo")
LOCAL_LIMIT = 2


def normal_text(value):
    text = unicodedata.normalize("NFKC", value or "").lower().replace("ё", "е")
    return re.sub(r"\s+", " ", text).strip()


def edit_distance(first, second):
    if len(first) < len(second):
        first, second = second, first
    previous = list(range(len(second) + 1))
    for row, symbol in enumerate(first, 1):
        current = [row]
        for column, other in enumerate(second, 1):
            current.append(min(previous[column] + 1,
                               current[column - 1] + 1,
                               previous[column - 1] + (symbol != other)))
        previous = current
    return previous[-1]


def error_rates(expected, actual):
    reference = normal_text(expected)
    hypothesis = normal_text(actual)
    letters = edit_distance(reference, hypothesis)
    words = edit_distance(reference.split(), hypothesis.split())
    return {
        "cer": letters / len(reference) if reference else None,
        "wer": words / len(reference.split()) if reference else None,
        "characters": len(reference),
        "letters_edited": letters,
        "words": len(reference.split()),
        "words_edited": words,
    }


def values_from_truth(truth):
    values = {}
    for field in ("recipient", "inn", "kpp", "account", "period", "address"):
        item = (truth.get("fields") or {}).get(field)
        if isinstance(item, dict):
            item = item.get("value")
        if item:
            values[field] = item
    total = metrics.normalize_value("total", (truth.get("fields") or {}).get("total"))
    if total:
        try:
            values["total"] = float(total)
        except (TypeError, ValueError):
            pass
    for code in truth.get("codes") or []:
        if code.get("code") == "БИК":
            values["bik"] = code.get("value")
        elif code.get("code") == "ОГРН":
            values["ogrn"] = code.get("value")
    return values


def expected_text(truth):
    return "\n".join(make_corpus.text_lines(values_from_truth(truth)))


def tesseract_version():
    binary = recognition.tesseract_path()
    if not binary:
        return None
    try:
        result = subprocess.run([binary, "--version"], capture_output=True, text=True,
                                timeout=30)
    except (OSError, subprocess.SubprocessError):
        return None
    lines = (result.stdout or result.stderr or "").splitlines()
    return lines[0].strip() if lines else None


def measure_corpus():
    manifest = json.loads((CORPUS / "manifest.json").read_text(encoding="utf-8"))
    rows = []
    grouped = {group: [] for group in GROUPS}
    rates = {group: {"characters": 0, "letters_edited": 0,
                     "words": 0, "words_edited": 0} for group in GROUPS}
    for item in manifest["documents"]:
        group = item.get("group")
        if group not in GROUPS or item.get("outcome") != "ok":
            continue
        truth = json.loads((CORPUS / "ground_truth" / (item["doc_id"] + ".json"))
                           .read_text(encoding="utf-8"))
        path = CORPUS / item["file"]
        started = time.perf_counter()
        text, angle = recognition.read_page_best(path, 1)
        duration = time.perf_counter() - started
        rates_for_doc = error_rates(expected_text(truth), text)
        fields = doc_fields.extract_fields(text)
        predicted = {key: value.get("value") for key, value in fields.items()
                     if value.get("value") is not None}
        counts = metrics.field_counts(truth.get("fields") or {}, predicted)
        grouped[group].append(counts)
        for key in ("characters", "letters_edited", "words", "words_edited"):
            rates[group][key] += rates_for_doc[key]
        rows.append({
            "doc_id": item["doc_id"],
            "group": group,
            "seconds": duration,
            "angle": angle,
            "characters": rates_for_doc["characters"],
            "cer": rates_for_doc["cer"],
            "wer": rates_for_doc["wer"],
            "fields": counts,
        })
    summary = {}
    for group in GROUPS:
        if not rows:
            continue
        rates_for_group = rates[group]
        field_summary = metrics.summarize_field_counts(grouped[group])
        summary[group] = {
            "documents": len(grouped[group]),
            "cer": (rates_for_group["letters_edited"] / rates_for_group["characters"]
                    if rates_for_group["characters"] else None),
            "wer": (rates_for_group["words_edited"] / rates_for_group["words"]
                    if rates_for_group["words"] else None),
            "characters": rates_for_group["characters"],
            "fields": field_summary,
            "seconds_total": sum(row["seconds"] for row in rows if row["group"] == group),
            "seconds_median": statistics.median(
                row["seconds"] for row in rows if row["group"] == group),
        }
    return rows, summary


def measure_local_photos():
    if not LOCAL_PHOTOS.is_dir():
        return []
    rows = []
    for index, path in enumerate(sorted(LOCAL_PHOTOS.iterdir())[:LOCAL_LIMIT], 1):
        if not path.is_file():
            continue
        started = time.perf_counter()
        text, angle = recognition.read_page_best(path, 1)
        rows.append({
            "photo": "local_photo_%02d" % index,
            "seconds": time.perf_counter() - started,
            "angle": angle,
            "characters": len(text),
            "digits": sum(1 for symbol in text if symbol.isdigit()),
            "lines": len([line for line in text.splitlines() if line.strip()]),
        })
    return rows


def build_report():
    rows, summary = measure_corpus()
    return {
        "date": datetime.now().isoformat(timespec="seconds"),
        "tesseract": {"path": recognition.tesseract_path(),
                      "version": tesseract_version()},
        "corpus": str(CORPUS),
        "documents": rows,
        "summary": summary,
        "local_photos": measure_local_photos(),
    }


def markdown(report):
    lines = [
        "# OCR-замер — %s" % report["date"][:10],
        "",
        "Tesseract: `%s` (%s)" % (report["tesseract"]["path"],
                                  report["tesseract"]["version"] or "версия не прочитана"),
        "Корпус: `%s`" % report["corpus"],
        "",
        "## Итог",
        "",
        "| Группа | Документов | CER | WER | Поля: P/R/F1 | Время, с (медиана) |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for group in GROUPS:
        data = report["summary"].get(group)
        if not data:
            continue
        precision, recall, f1 = data["fields"]["micro"]
        lines.append("| %s | %d | %s | %s | %.3f/%.3f/%.3f | %.3f |" % (
            group, data["documents"],
            "—" if data["cer"] is None else "%.3f" % data["cer"],
            "—" if data["wer"] is None else "%.3f" % data["wer"],
            precision, recall, f1, data["seconds_median"]))
    lines += [
        "",
        "CER и WER — доля правок символов и слов относительно эталонного текста;",
        "меньше — лучше. Поля — микро-точность, полнота и F1 по семи реквизитам.",
        "",
        "## Документы",
        "",
        "| Документ | Группа | Время, с | знаков | CER | WER |",
        "|---|---|---:|---:|---:|---:|",
    ]
    for row in report["documents"]:
        lines.append("| %s | %s | %.3f | %d | %.3f | %.3f |" % (
            row["doc_id"], row["group"], row["seconds"], row["characters"],
            row["cer"] or 0.0, row["wer"] or 0.0))
    if report["local_photos"]:
        lines += [
            "",
            "## Локальные фото",
            "",
            "Содержимое не сохраняется: только время и объём текста.",
            "",
            "| Фото | Время, с | знаков | цифр | строк |",
            "|---|---:|---:|---:|---:|",
        ]
        for row in report["local_photos"]:
            lines.append("| %s | %.3f | %d | %d | %d |" % (
                row["photo"], row["seconds"], row["characters"],
                row["digits"], row["lines"]))
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", help="куда сохранить JSON")
    parser.add_argument("--md", help="куда сохранить таблицу Markdown")
    args = parser.parse_args()
    report = build_report()
    if args.json:
        target = Path(args.json)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                          encoding="utf-8")
        print("JSON:", target)
    if args.md:
        target = Path(args.md)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(markdown(report), encoding="utf-8")
        print("MD:", target)
    print(markdown(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
