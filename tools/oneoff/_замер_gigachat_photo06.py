# -*- coding: utf-8 -*-
r"""Замер GigaChat по 39 вырезам photo_06 через шлюз MultiTool.

Картинки (вырезы photo_06, запас 12%) загружаются в /gigachat/files
(purpose=general), затем /gigachat/chat/completions с attachments=[file_id].
Модель GigaChat-3.5-432B-A28B, промпт P1 и контекст листка (sheet_context) —
как в замере qwen3-vl-4b-instruct.

Адрес и токен шлюза берутся из окружения (GIGATOOL_GATEWAY_URL,
GIGATOOL_DEEPSEEK_GATEWAY_TOKEN) и не печатаются. Ответы — в
tests/corpus_local/... (вне git); в stdout — только счётчики.

Запуск:
    .venv\Scripts\python.exe tools\oneoff\_замер_gigachat_photo06.py --limit 2
    .venv\Scripts\python.exe tools\oneoff\_замер_gigachat_photo06.py
"""
from __future__ import annotations

import argparse
import json
import os
import statistics
import sys
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import vision  # noqa: E402
from tools.vision_crops import (  # noqa: E402
    MARGIN_FRACTION,
    _unique_metric,
    aggregate,
    sheet_context,
)
from tools.vision_reference_apply import extract_numbers  # noqa: E402

OUT = ROOT / "tests" / "corpus_local" / "vision-crops-2026-12-21"
CROPS = OUT / "crops_qwen3vl4binstruct"
RUN = OUT / "run"
REFERENCE = (ROOT / "tests" / "corpus_local" / "vision-reference-done" /
             "vision-reference-done-photo_06.json")
PROMPT_FILE = OUT / "prompt_qwen3vl4b_p1.txt"
VARIANT = "gigachat"
MODEL = "GigaChat-3.5-432B-A28B"


def _gateway():
    base = os.environ.get("GIGATOOL_GATEWAY_URL", "").strip().rstrip("/")
    token = os.environ.get("GIGATOOL_DEEPSEEK_GATEWAY_TOKEN", "").strip()
    if not base or not token:
        raise SystemExit("нет GIGATOOL_GATEWAY_URL / GIGATOOL_DEEPSEEK_GATEWAY_TOKEN")
    return base, token


def _post(url, data, headers, timeout=180):
    """POST JSON; на 429/5xx — пауза и повтор (до 5 попыток)."""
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


def _upload(base, token, path):
    boundary = "----mt-" + uuid.uuid4().hex
    head = (
        "--%s\r\nContent-Disposition: form-data; name=\"purpose\"\r\n\r\ngeneral\r\n"
        "--%s\r\nContent-Disposition: form-data; name=\"file\"; filename=\"%s\"\r\n"
        "Content-Type: image/png\r\n\r\n" % (boundary, boundary, path.name)
    ).encode("utf-8")
    body = head + path.read_bytes() + ("\r\n--%s--\r\n" % boundary).encode("ascii")
    headers = {
        "Authorization": "Bearer " + token,
        "User-Agent": "GigaChat-MultiTool",
        "Content-Type": "multipart/form-data; boundary=" + boundary,
    }
    response = _post(base + "/gigachat/files", body, headers, timeout=120)
    file_id = response.get("id")
    if not file_id:
        raise RuntimeError("нет id в ответе загрузки: %s" % str(response)[:200])
    return file_id


def _ask(base, token, resolved_prompt, file_id):
    payload = {
        "model": MODEL,
        "messages": [{"role": "user", "content": resolved_prompt,
                      "attachments": [file_id]}],
        "temperature": 0,
        "max_tokens": 200,
    }
    headers = {
        "Authorization": "Bearer " + token,
        "User-Agent": "GigaChat-MultiTool",
        "Content-Type": "application/json; charset=utf-8",
    }
    response = _post(base + "/gigachat/chat/completions",
                     json.dumps(payload, ensure_ascii=False).encode("utf-8"),
                     headers, timeout=180)
    message = (response.get("choices") or [{}])[0].get("message") or {}
    return str(message.get("content") or "").strip()


def _cache(path):
    if path.exists():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            return None
    return None


def _read_row(base, token, crop_path, cache_path, resolved_prompt, force):
    cached = None if force else _cache(cache_path)
    if (cached and cached.get("status") in ("ok", "empty")
            and cached.get("model") == MODEL
            and cached.get("prompt") == resolved_prompt):
        cached["cached"] = True
        return cached
    started = time.perf_counter()
    try:
        file_id = _upload(base, token, crop_path)
        text = _ask(base, token, resolved_prompt, file_id)
        entry = {"status": "ok" if text else "empty", "error": None,
                 "seconds": round(time.perf_counter() - started, 3),
                 "text": text, "model": MODEL, "prompt": resolved_prompt,
                 "cached": False}
    except Exception as problem:  # noqa: BLE001
        entry = {"status": "error", "error": "%s: %s" % (type(problem).__name__, problem),
                 "seconds": round(time.perf_counter() - started, 3),
                 "text": "", "model": MODEL, "prompt": resolved_prompt,
                 "cached": False}
    cache_path.write_text(json.dumps(entry, ensure_ascii=False, indent=2),
                          encoding="utf-8")
    return entry


def _sets(expected_text, observed_text):
    expected = set(extract_numbers(str(expected_text or "")))
    observed = set(extract_numbers(str(observed_text or ""), strip_lists=True))
    return expected, observed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--prompt-file", default=str(PROMPT_FILE))
    parser.add_argument("--variant", default=VARIANT)
    parser.add_argument("--reference", default=str(REFERENCE))
    parser.add_argument("--crops-dir", default=str(CROPS))
    parser.add_argument("--out", default=str(OUT))
    parser.add_argument("--photo-id", default="photo_06")
    args = parser.parse_args()

    out_dir = Path(args.out)
    crops_dir = Path(args.crops_dir)
    base, token = _gateway()
    rows = json.loads(Path(args.reference).read_text(encoding="utf-8"))
    prompt = Path(args.prompt_file).read_text(encoding="utf-8").strip()
    context = {"meaning": sheet_context(rows)}
    resolved = vision.prompt_with_context(prompt, context)
    limit = len(rows) if not args.limit else min(args.limit, len(rows))

    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "run").mkdir(parents=True, exist_ok=True)
    records = []
    expected_union = set()
    observed_union = set()
    for number, row in enumerate(rows[:limit], 1):
        crop_path = crops_dir / ("row_%02d.png" % number)
        entry = _read_row(base, token, crop_path,
                          out_dir / "run" / ("%s_row_%02d.json" % (args.variant, number)),
                          resolved, args.force)
        expected, observed = _sets(row.get("value"), entry.get("text"))
        expected_union |= expected
        observed_union |= observed
        record = {
            "row": number,
            "vlm_status": entry.get("status"),
            "vlm_seconds": entry.get("seconds"),
            "vlm_cached": bool(entry.get("cached")),
            "expected_count": len(expected),
            "vlm": {
                "observed": len(observed),
                "matched": len(expected & observed),
                "extra": len(observed - expected),
                "missing": len(expected - observed),
                "exact": bool(expected) and observed == expected,
                "disjoint": bool(expected) and not (expected & observed),
                "single_other": (bool(expected) and len(observed) == 1
                                 and not (expected & observed)),
                "no_overlap": bool(expected) and not (expected & observed),
            },
        }
        records.append(record)
        print("строка %02d: vlm %d/%d [%s]" % (
            number, record["vlm"]["matched"], record["expected_count"],
            record["vlm_status"]), flush=True)

    numeric = [item for item in records if item["expected_count"]]
    summary = {
        "rows": len(records),
        "rows_with_reference_numbers": len(numeric),
        "vlm": {
            "rows": aggregate(records, "vlm"),
            "unique": _unique_metric(expected_union, observed_union),
        },
        "unique_reference": len(expected_union),
        "exact_rows": {"vlm": sum(1 for item in records if item["vlm"]["exact"])},
        "vlm_statuses": {status: sum(1 for item in records
                                     if item["vlm_status"] == status)
                         for status in {item["vlm_status"] for item in records}},
        "vlm_median_seconds": statistics.median(
            [item["vlm_seconds"] for item in records
             if item["vlm_seconds"] is not None]),
        "row_records": records,
        "variant": args.variant,
        "margin": MARGIN_FRACTION,
        "model": MODEL,
        "photo": args.photo_id,
        "reference": str(Path(args.reference)),
        "prompt": prompt,
        "sheet_context": True,
        "context": context,
        "note": "GigaChat (РФ, облако) через шлюз MultiTool; вырезы отправлены в сервис",
    }
    target = out_dir / ("summary_%s.json" % args.variant)
    target.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({
        "rows": summary["rows"],
        "rows_with_reference_numbers": summary["rows_with_reference_numbers"],
        "exact_rows": summary["exact_rows"],
        "vlm_statuses": summary["vlm_statuses"],
        "median_seconds": summary["vlm_median_seconds"],
        "vlm_rows": summary["vlm"]["rows"],
        "vlm_unique": summary["vlm"]["unique"],
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()
