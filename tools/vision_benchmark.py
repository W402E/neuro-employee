# -*- coding: utf-8 -*-
"""Замер видящих моделей на локальных фото через Ollama /api/chat.

Сырые ответы пишутся только в `tests/corpus_local/vision-results` (вне git).
В отчёт попадают время, объём ответа и признак, откуда взят ответ:
`content` или обход `thinking` для qwen3-vl при отключённом мышлении.
"""
from __future__ import annotations

import argparse
import base64
import json
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import settings                       # noqa: E402

DEFAULT_MODELS = ("qwen3-vl:2b", "qwen2.5vl:3b")
LOCAL_PHOTOS = ROOT / "tests" / "corpus_local" / "Photos-1-001"
RAW_DIR = ROOT / "tests" / "corpus_local" / "vision-results"
PROMPT = (
    "Это фото документа. Ответь по-русски, кратко, до 12 строк: "
    "1) что это за документ; 2) если есть таблица — назови столбцы и 3–5 строк "
    "с цифрами; 3) если есть рукописные цифры — назови их отдельно. "
    "Не пиши фамилии, адреса и длинные номера. Если не видно — скажи «не видно»."
)
NUM_PREDICT = 512


def prompt_for(model):
    return PROMPT + (" /no_think" if model.startswith("qwen3-vl") else "")


def images(count):
    found = sorted(LOCAL_PHOTOS.iterdir()) if LOCAL_PHOTOS.is_dir() else []
    return [(f"local_photo_{index:02d}", path)
            for index, path in enumerate(found[:count], 1) if path.is_file()]


def ask(model, path):
    payload = {
        "model": model,
        "messages": [{
            "role": "user",
            "content": prompt_for(model),
            "images": [base64.b64encode(path.read_bytes()).decode("ascii")],
        }],
        "stream": False,
        "options": {"temperature": 0, "num_predict": NUM_PREDICT, "num_ctx": 4096},
    }
    if model.startswith("qwen3-vl"):
        payload["think"] = False
    request = urllib.request.Request(
        settings.ollama_url() + "/api/chat",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    started = time.perf_counter()
    try:
        with urllib.request.urlopen(request, timeout=180) as response:
            data = json.loads(response.read().decode("utf-8"))
    except (OSError, urllib.error.URLError) as problem:
        return {"status": "error", "error": str(problem)[:200],
                "seconds": time.perf_counter() - started}
    message = data.get("message") or {}
    content = message.get("content") or ""
    thinking = message.get("thinking") or ""
    answer = content or thinking
    return {
        "status": "ok" if data.get("done") else "incomplete",
        "seconds": time.perf_counter() - started,
        "content": content,
        "thinking": thinking,
        "answer": answer,
        "answer_source": "content" if content else ("thinking" if thinking else "empty"),
        "characters": len(answer),
        "digits": sum(1 for symbol in answer if symbol.isdigit()),
        "lines": len([line for line in answer.splitlines() if line.strip()]),
        "thinking_characters": len(thinking),
    }


def stop_model(model):
    try:
        subprocess.run(["ollama", "stop", model], capture_output=True, text=True,
                       timeout=60)
    except (OSError, subprocess.SubprocessError):
        pass


def run(models, count):
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    photos = images(count)
    results = []
    for model in models:
        for label, path in photos:
            result = ask(model, path)
            result.update({"model": model, "photo": label})
            stem = model.replace(":", "_").replace("/", "_") + "__" + label
            if result.get("status") == "ok":
                (RAW_DIR / (stem + ".txt")).write_text(
                    "CONTENT\n" + result["content"] + "\n\nTHINKING\n"
                    + result["thinking"] + "\n", encoding="utf-8")
            results.append(result)
            print("%s %s: %s, %.2f с, знаков %s, источник %s" % (
                model, label, result["status"], result["seconds"],
                result.get("characters"), result.get("answer_source")), flush=True)
        stop_model(model)
    return results


def markdown(results):
    models = []
    for row in results:
        if row["model"] not in models:
            models.append(row["model"])
    lines = [
        "# Видящие модели — замер — %s" % datetime.now().isoformat(timespec="seconds"),
        "",
        "Модели: %s; фото: %s." % (
            ", ".join(models), ", ".join(
                sorted({row["photo"] for row in results}))),
        "Вызов: локальная Ollama `/api/chat`, одна картинка за вызов, "
        "`temperature=0`, `num_predict=512`, `num_ctx=4096`; для qwen3-vl "
        "`think=false` и `/no_think`.",
        "",
        "| Модель | Фото | Итог | Время, с | Знаков | Цифр | Строк | Ответ из |",
        "|---|---|---|---:|---:|---:|---:|---|",
    ]
    for row in results:
        lines.append("| %s | %s | %s | %.2f | %s | %s | %s | %s |" % (
            row["model"], row["photo"], row["status"], row["seconds"],
            row.get("characters", "—"), row.get("digits", "—"),
            row.get("lines", "—"), row.get("answer_source", "—")))
    lines += [
        "",
        "Сырые ответы лежат вне git: `tests/corpus_local/vision-results/`.",
        "",
    ]
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--models", nargs="+", default=list(DEFAULT_MODELS))
    parser.add_argument("--images", type=int, default=2)
    parser.add_argument("--json", help="куда сохранить сводку JSON")
    parser.add_argument("--md", help="куда сохранить таблицу Markdown")
    args = parser.parse_args()
    results = run(args.models, args.images)
    public_results = [
        {key: value for key, value in row.items()
         if key not in ("content", "thinking", "answer")}
        for row in results
    ]
    payload = {
        "date": datetime.now().isoformat(timespec="seconds"),
        "models": args.models,
        "images": args.images,
        "prompt": PROMPT,
        "prompt_qwen3_vl": prompt_for("qwen3-vl:2b"),
        "results": public_results,
    }
    if args.json:
        target = Path(args.json)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
                          encoding="utf-8")
        print("JSON:", target)
    if args.md:
        target = Path(args.md)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(markdown(results), encoding="utf-8")
        print("MD:", target)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
