# -*- coding: utf-8 -*-
"""Собрать ответы модели по законам для ручной разметки.

Каждый вопрос спрашивается в отдельном процессе с ограничением времени:
так один зависший вызов не останавливает весь набор. Результат —
`docs/metrics/answers-<дата>.json`: вопрос, ответ, источник, проверки кодом
и найденные фрагменты. Ручная разметка — в `docs/metrics/manual-annotation-<дата>.xlsx`.

Запуск из корня проекта:
    .venv\\Scripts\\python.exe tools\\annotation_answers.py
"""
from __future__ import annotations

import json
import subprocess
import sys
import time
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

QUESTIONS = [
    "Как часто проверяют дымовые и вентиляционные каналы в многоквартирном доме?",
    "Кто обеспечивает надлежащее содержание дымовых и вентиляционных каналов?",
    "Что указывают в акте обследования дымовых и вентиляционных каналов?",
    "Какие осмотры общего имущества бывают и когда проводятся текущие?",
    "Какая минимальная температура воздуха должна быть в квартире?",
    "Какой расчётный период для оплаты коммунальных услуг?",
    "Что такое обезличивание персональных данных?",
    "Когда выдаётся паспорт готовности к отопительному периоду?",
    "Что входит в работы по содержанию систем вентиляции и дымоудаления?",
    "Какая ставка налога на прибыль в 2026 году?",
]
TIMEOUT_SECONDS = 240
OUT = ROOT / "docs" / "metrics" / ("answers-%s.json" % date.today().isoformat())


def answer_one(index: int) -> dict:
    import core                        # noqa: PLC0415 — импорт только в рабочем процессе

    result = core.answer_by_laws(QUESTIONS[index])
    return {
        "id": "Q%02d" % (index + 1),
        "question": result["question"],
        "answer": result["answer"],
        "source": result["source"],
        "source_ok": result["source_ok"],
        "refusal": result["refusal"],
        "numbers_outside": result["numbers_outside"],
        "matches": [
            {
                "document": item.get("document", ""),
                "clause": item.get("clause", ""),
                "text": item.get("text", ""),
                "overlap": item.get("overlap"),
            }
            for item in result.get("matches", [])
        ],
    }


def ask_in_child(index: int) -> dict:
    command = [sys.executable, str(Path(__file__).resolve()), "--one", str(index)]
    started = time.perf_counter()
    try:
        completed = subprocess.run(
            command,
            cwd=str(ROOT),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=TIMEOUT_SECONDS,
        )
    except subprocess.TimeoutExpired:
        return {
            "id": "Q%02d" % (index + 1),
            "question": QUESTIONS[index],
            "error": "таймаут %d с" % TIMEOUT_SECONDS,
            "elapsed": round(time.perf_counter() - started, 2),
        }
    elapsed = round(time.perf_counter() - started, 2)
    if completed.returncode != 0:
        return {
            "id": "Q%02d" % (index + 1),
            "question": QUESTIONS[index],
            "error": "код %d: %s" % (completed.returncode,
                                     (completed.stderr or completed.stdout or "")[-1000:]),
            "elapsed": elapsed,
        }
    try:
        raw = completed.stdout.strip()
        result = json.loads(raw)
    except Exception as problem:        # noqa: BLE001 — покажем, что именно не разобралось
        return {
            "id": "Q%02d" % (index + 1),
            "question": QUESTIONS[index],
            "error": "ответ не разобран: %s; %s" % (type(problem).__name__, raw[-1000:]),
            "elapsed": elapsed,
        }
    result["elapsed"] = elapsed
    return result


def main() -> int:
    if "--one" in sys.argv:
        index = int(sys.argv[sys.argv.index("--one") + 1])
        print(json.dumps(answer_one(index), ensure_ascii=False))
        return 0

    import core                        # noqa: PLC0415

    if not core.engine_live():
        print("Ollama не отвечает: ответы модели не собраны.")
        return 2
    records = []
    for index, question in enumerate(QUESTIONS):
        print("Спрашиваю Q%02d..." % (index + 1), flush=True)
        item = ask_in_child(index)
        records.append(item)
        if "error" in item:
            print("  ошибка: %s" % item["error"], flush=True)
        else:
            print("  %.1f с; источник: %s" % (item["elapsed"], item.get("source", "")),
                  flush=True)
        OUT.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "date": date.today().isoformat(),
            "model": core.TEXT_MODEL,
            "vector_model": core.VECTOR_MODEL,
            "base_records": len(core.load_base()),
            "timeout_seconds": TIMEOUT_SECONDS,
            "questions": records,
        }
        OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print("Сохранено:", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
