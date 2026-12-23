# -*- coding: utf-8 -*-
r"""GigaChat: целая страница photo_06 (промпты lines и json, контекст листка).

Фото поворачивается по orientation эталона и уходит в GigaChat через шлюз
MultiTool: /gigachat/files → /gigachat/chat/completions. Разбор и оценка — теми же
функциями, что у локальных моделей (tools/vision_wholepage.py). Сырые ответы и
сводки — в tests/corpus_local/ (вне git); в stdout — только счётчики.

Запуск:
    .venv\Scripts\python.exe tools\oneoff\_замер_gigachat_photo06_целиком.py
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request
import uuid
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import vision  # noqa: E402
from tools import vision_wholepage as wp  # noqa: E402
from tools.vision_crops import sheet_context  # noqa: E402

OUT = ROOT / "tests" / "corpus_local" / "vision-monitor-2026-12-23"
MODEL = "GigaChat-3.5-432B-A28B"
MAX_TOKENS = 1024
TIMEOUT = 180


def _gateway():
    base = os.environ.get("GIGATOOL_GATEWAY_URL", "").strip().rstrip("/")
    token = os.environ.get("GIGATOOL_DEEPSEEK_GATEWAY_TOKEN", "").strip()
    if not base or not token:
        raise SystemExit("нет GIGATOOL_GATEWAY_URL / GIGATOOL_DEEPSEEK_GATEWAY_TOKEN")
    return base, token


def _post(url, data, headers, timeout=TIMEOUT):
    req = urllib.request.Request(url, data=data, headers=headers, method="POST")
    last = None
    for attempt in range(5):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as response:
                return json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as problem:
            body = problem.read().decode("utf-8", "replace")[:300]
            last = "HTTP %s: %s" % (problem.code, body)
            if problem.code in (429, 500, 502, 503, 504) and attempt < 4:
                time.sleep(5 * (attempt + 1))
                continue
            break
        except Exception as problem:  # noqa: BLE001
            last = "%s: %s" % (type(problem).__name__, problem)
            if attempt < 4:
                time.sleep(3 * (attempt + 1))
                continue
            break
    raise RuntimeError(last or "запрос не выполнен")


def _upload_bytes(base, token, payload, filename):
    boundary = "----mt-" + uuid.uuid4().hex
    head = (
        "--%s\r\nContent-Disposition: form-data; name=\"purpose\"\r\n\r\ngeneral\r\n"
        "--%s\r\nContent-Disposition: form-data; name=\"file\"; filename=\"%s\"\r\n"
        "Content-Type: image/jpeg\r\n\r\n" % (boundary, boundary, filename)
    ).encode("utf-8")
    body = head + payload + ("\r\n--%s--\r\n" % boundary).encode("ascii")
    headers = {
        "Authorization": "Bearer " + token,
        "User-Agent": "GigaChat-MultiTool",
        "Content-Type": "multipart/form-data; boundary=" + boundary,
    }
    response = _post(base + "/gigachat/files", body, headers, timeout=120)
    file_id = response.get("id")
    if not file_id:
        raise RuntimeError("нет id в ответе загрузки")
    return file_id


def _ask(base, token, resolved_prompt, file_id):
    payload = {
        "model": MODEL,
        "messages": [{"role": "user", "content": resolved_prompt,
                      "attachments": [file_id]}],
        "temperature": 0,
        "max_tokens": MAX_TOKENS,
    }
    headers = {
        "Authorization": "Bearer " + token,
        "User-Agent": "GigaChat-MultiTool",
        "Content-Type": "application/json; charset=utf-8",
    }
    response = _post(base + "/gigachat/chat/completions",
                     json.dumps(payload, ensure_ascii=False).encode("utf-8"),
                     headers, timeout=TIMEOUT)
    message = (response.get("choices") or [{}])[0].get("message") or {}
    return str(message.get("content") or "").strip()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--styles", default="lines,json")
    args = parser.parse_args()
    base, token = _gateway()
    rows = json.loads(wp.REFERENCE.read_text(encoding="utf-8"))
    orientation = int(rows[0].get("orientation") or 0) if rows else 0
    context_text = sheet_context(rows)
    context = {"meaning": context_text} if context_text else None
    payload, image_size = wp.image_payload(wp.PHOTO, orientation, max_side=0)
    prefix = wp._slug(MODEL)
    (OUT / "run").mkdir(parents=True, exist_ok=True)
    for style in [item.strip() for item in args.styles.split(",") if item.strip()]:
        prompt = wp.PROMPTS[style]
        resolved = vision.prompt_with_context(prompt, context)
        started = time.perf_counter()
        try:
            file_id = _upload_bytes(base, token, payload, "photo_06_whole.jpg")
            text = _ask(base, token, resolved, file_id)
            status, error = "ok", None
        except Exception as problem:  # noqa: BLE001
            text, status = "", "error"
            error = "%s: %s" % (type(problem).__name__, problem)
        seconds = time.perf_counter() - started
        raw_name = "wholepage_%s_%s.json" % (prefix, style)
        (OUT / "run" / raw_name).write_text(json.dumps({
            "model": MODEL, "style": style, "prompt": prompt, "context": context,
            "status": status, "error": error, "seconds": round(seconds, 3),
            "text": text,
        }, ensure_ascii=False, indent=2), encoding="utf-8")
        metrics = wp.score(rows, text, style)
        summary = {
            "date": datetime.now().isoformat(timespec="seconds"),
            "model": MODEL,
            "prompt_id": style,
            "prompt": prompt,
            "context": context,
            "photo": "photo_06",
            "reference_rows": len(rows),
            "numeric_rows": sum(1 for row in rows if wp._numbers(row.get("value"))),
            "image_size": list(image_size),
            "max_side": 0,
            "num_predict": MAX_TOKENS,
            "timeout": TIMEOUT,
            "call_seconds": round(seconds, 3),
            "status": status,
            "error": error,
            "metrics": metrics,
            "raw_chars": len(text),
            "raw_path": str(OUT / "run" / raw_name),
            "note": ("целая страница; контекст листка; значения не публикуются; "
                     "GigaChat (РФ, облако) через шлюз MultiTool"),
        }
        (OUT / ("summary_%s_%s.json" % (prefix, style))).write_text(
            json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
        print("%s %s: статус %s; верных строк %s/%s; уникальных %s/%s; "
              "полнота %s; точность %s; время %.1f с" % (
                  MODEL, style, status,
                  metrics["fully_correct_rows"], metrics["numeric_rows"],
                  metrics["unique_matched"], metrics["unique_reference"],
                  metrics["recall"], metrics["precision"], seconds), flush=True)


if __name__ == "__main__":
    main()
