# -*- coding: utf-8 -*-
"""Замер qwen2.5vl:3b на локальных фото с рукописными цифрами.

Один вызов — одна картинка, через `vision.read_crop` (локальная Ollama /api/chat),
temperature 0. Сырые ответы лежат в `tests/corpus_local/vision-stage0/run/` (вне git).
В отчёт попадают только идентификаторы файлов, время, число цифр и повторяемость.
"""
from __future__ import annotations

import argparse
import io
import json
import re
import statistics
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import vision                         # noqa: E402
from PIL import Image                  # noqa: E402

PHOTOS = ROOT / "tests" / "corpus_local" / "Photos-1-001"
RAW_DIR = ROOT / "tests" / "corpus_local" / "vision-stage0" / "run"
PROMPT = (
    "Перечисли только рукописные цифры и подписи к ним. Каждая строка: "
    "поле: значение. Не пиши ФИО, адреса, телефоны и длинные номера. "
    "Если рукописных цифр нет — напиши «нет»."
)
SELECTION_NOTE = (
    "Отбор: из 6 локальных фото выбраны 5 с рукописными цифрами (photo_02–photo_06). "
    "Короткий вопрос «есть ли рукописные цифры?» задан 10 изображениям: 6 фото и "
    "4 экрана; 10 вызовов на отбор. Этот файл считает только основной замер."
)


def image_payload(path):
    image = Image.open(path).convert("RGB")
    image.thumbnail((1024, 1024))
    buffer = io.BytesIO()
    image.save(buffer, format="JPEG", quality=85)
    return buffer.getvalue()


def strip_list_numbers(text):
    return re.sub(r"(?m)^\s*\d+[.)]\s*", "", text or "")


def numbers(text):
    return re.findall(r"\d+(?:[.,]\d+)?", strip_list_numbers(text))


def line_count(text):
    return len([line for line in (text or "").splitlines() if line.strip()])


def run(selected, rounds, stop_model):
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    vision._reset_state()
    vision.clear_cache()
    if stop_model:
        subprocess.run(["ollama", "stop", "qwen2.5vl:3b"],
                       capture_output=True, text=True, timeout=60)
    rows = []
    for number in selected:
        path = sorted(PHOTOS.iterdir())[number - 1]
        payload = image_payload(path)
        entry = {"photo": "local_photo_%02d" % number, "rounds": []}
        for round_number in range(1, rounds + 1):
            was_warm = vision.is_warm()
            started = time.perf_counter()
            result = vision.read_crop(payload, kind="stage0", prompt=PROMPT,
                                      use_cache=False)
            seconds = time.perf_counter() - started
            text = result.get("text") or ""
            (RAW_DIR / ("photo_%02d_round%d.txt" % (number, round_number))).write_text(
                text, encoding="utf-8")
            entry["rounds"].append({
                "round": round_number,
                "status": result.get("status"),
                "error": result.get("error"),
                "cold": not was_warm,
                "seconds": seconds,
                "characters": len(text),
                "lines": line_count(text),
                "numbers": len(numbers(text)),
                "number_set": sorted(set(numbers(text))),
            })
        rows.append(entry)
    return rows


def summarize(rows):
    cold = [item["seconds"] for row in rows for item in row["rounds"] if item["cold"]]
    warm = [item["seconds"] for row in rows for item in row["rounds"] if not item["cold"]]
    per_photo = []
    for row in rows:
        first = row["rounds"][0] if row["rounds"] else {}
        second = row["rounds"][1] if len(row["rounds"]) > 1 else {}
        first_set = set(first.get("number_set") or [])
        second_set = set(second.get("number_set") or [])
        union = first_set | second_set
        per_photo.append({
            "photo": row["photo"],
            "seconds": [item["seconds"] for item in row["rounds"]],
            "lines": [item["lines"] for item in row["rounds"]],
            "numbers": [item["numbers"] for item in row["rounds"]],
            "repeat_match": (first_set == second_set) if rows else False,
            "repeated_numbers": len(first_set & second_set),
            "union_numbers": len(union),
            "statuses": [item["status"] for item in row["rounds"]],
        })
    return {
        "calls": sum(len(row["rounds"]) for row in rows),
        "cold_seconds": cold,
        "warm_seconds": warm,
        "warm_median": statistics.median(warm) if warm else None,
        "photos": per_photo,
        "public_photos": len(rows),
        "photos_with_any_number": sum(1 for row in rows
                                       if any(item["numbers"] for item in row["rounds"])),
    }


def markdown(rows, summary):
    lines = [
        "# Видящий модуль: этап 0 — замер qwen2.5vl:3b — 20.12.2026",
        "",
        "## Набор и вызовы",
        "",
        SELECTION_NOTE,
        "",
        "Основной замер: %d фото × %d прохода = **%d вызовов**. "
        "Один вызов — одна картинка, локальная Ollama `/api/chat`, `temperature=0`, "
        "`keep_alive=10m`; кэш в замере не использовался." % (
            summary["public_photos"], len(rows[0]["rounds"]) if rows else 0,
            summary["calls"]),
        "",
        "Время: холодный вызов — %s; тёплые — медиана %s с." % (
            ", ".join("%.2f" % value for value in summary["cold_seconds"]) or "—",
            "—" if summary["warm_median"] is None else "%.2f" % summary["warm_median"]),
        "Таймауты модуля: 180 с на холодный вызов, 90 с на последующие; "
        "`keep_alive=10m`.",
        "",
        "## Фото",
        "",
        "| Фото | Вызовы, с | Статусы | Строк в проходах | Цифр в проходах | Уникальных | Повторяемость |",
        "|---|---:|---|---:|---:|---:|---|",
    ]
    for row in summary["photos"]:
        lines.append("| %s | %s | %s | %s | %s | %d | %s |" % (
            row["photo"],
            " / ".join("%.2f" % value for value in row["seconds"]),
            " / ".join(row["statuses"]),
            " / ".join(str(value) for value in row["lines"]),
            " / ".join(str(value) for value in row["numbers"]),
            row["union_numbers"],
            "да" if row["repeat_match"] else "нет (%d из %d)" % (
                row["repeated_numbers"], row["union_numbers"])))
    lines += [
        "",
        "Большое число цифр при малом числе уникальных — признак повторов модели, "
        "а не признак точности.",
        "",
        "",
        "## Точность",
        "",
        "Независимого эталона для рукописных цифр в локальном наборе нет, поэтому "
        "точность в строгом смысле не измерена. Ниже — то, что можно честно "
        "утверждать по этому замеру:",
        "",
        "* Ответ с цифрами получен: **%d из %d фото**." % (
            summary["photos_with_any_number"], summary["public_photos"]),
        "* Повторяемость двух проходов (совпал весь набор чисел): **%d из %d фото**." % (
            sum(1 for row in summary["photos"] if row["repeat_match"]),
            summary["public_photos"]),
        "* Число прочитанных цифровых значений — в таблице; значения и имена "
        "не публикуются.",
        "",
        "Для точности нужен эталон: ручная разметка пользователя или документ-источник "
        "с теми же числами. Без него метка «подтверждено» имеет право ставить только "
        "перекрёстная проверка этапа 2 (Tesseract + VLM + арифметика).",
        "",
        "## Границы",
        "",
        "* Набор мал: 5 локальных фото; содержимое — персональные документы, в отчёт "
        "не попало.",
        "* Модель на части фото даёт длинные повторы (видно по числу цифр); это повод "
        "не доверять одному ответу.",
        "* Время зависит от загрузочной машины; первый вызов включает холодную загрузку.",
        "",
        "Сырые ответы: `tests/corpus_local/vision-stage0/run/` (вне git).",
    ]
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--photos", nargs="+", type=int, default=[2, 3, 4, 5, 6])
    parser.add_argument("--rounds", type=int, default=2)
    parser.add_argument("--json", help="куда сохранить сводку JSON")
    parser.add_argument("--md", help="куда сохранить отчёт Markdown")
    parser.add_argument("--keep-model", action="store_true",
                        help="не останавливать модель перед замером")
    args = parser.parse_args()
    rows = run(args.photos, args.rounds, stop_model=not args.keep_model)
    summary = summarize(rows)
    if args.json:
        target = Path(args.json)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps({
            "date": datetime.now().isoformat(timespec="seconds"),
            "model": vision.settings.vision_model(),
            "calls": summary["calls"],
            "cold_seconds": summary["cold_seconds"],
            "warm_seconds": summary["warm_seconds"],
            "warm_median": summary["warm_median"],
            "photos": summary["photos"],
            "selection_calls": 10,
            "accuracy": None,
            "accuracy_note": "эталона для рукописных цифр нет; считана повторяемость",
        }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print("JSON:", target)
    if args.md:
        target = Path(args.md)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(markdown(rows, summary), encoding="utf-8")
        print("MD:", target)
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
