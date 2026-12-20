# -*- coding: utf-8 -*-
"""Метрики качества на синтетическом корпусе этапа 2.

Запуск из корня проекта:
    python tools\\metrics.py
Результат: docs/metrics/report-<дата>.md. Если измерить не удалось,
скрипт пишет шаблон со status: «ожидает измерения».
"""
import json
import math
import os
import platform
import re
import statistics
import sys
import time
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import codes as codes_module          # noqa: E402
import doc_fields                     # noqa: E402
import document_io                    # noqa: E402
import recognition                    # noqa: E402

CORPUS = ROOT / "tests" / "corpus"
REPORTS = ROOT / "docs" / "metrics"
FIELD_NAMES = ("recipient", "inn", "kpp", "account", "total", "period", "address")
CHECK_GROUPS = ("text", "scan", "photo")


class FakeUpload:
    def __init__(self, path):
        self.name = path.name
        self._data = path.read_bytes()

    def getvalue(self):
        return self._data


def normalize_value(field, value):
    if value is None:
        return None
    text = str(value).strip()
    if isinstance(value, float):
        text = "{:.2f}".format(value)
    if field == "total":
        compact = re.sub(r"[\s\u00a0\u202f]", "", text).replace(",", ".")
        match = re.search(r"-?\d+(?:\.\d+)?", compact)
        return ("%.2f" % float(match.group(0))) if match else compact
    if field in ("inn", "kpp", "bik", "account", "ogrn"):
        return re.sub(r"\s+", "", text).upper()
    text = text.lower().replace("ё", "е")
    text = re.sub(r"[«»\"']", "", text)
    text = re.sub(r"\s+", " ", text).strip(" .,;:")
    if field == "recipient":
        text = re.sub(r"^(?:ооо|оао|зао|пао|муп|гуп|фгуп|тсж|жск|нко|ао|ип)\s+", "", text)
    if field == "period":
        text = re.sub(r"\s+г\.?$", "", text).strip()
    return text


def extract(path, decode_codes=True):
    upload = FakeUpload(path)
    started = time.perf_counter()
    pages, _name, needs_ocr, temp_path = document_io.read_document(upload)
    try:
        text = "\n".join(page["text"] for page in pages)
        qr_text = ""
        if decode_codes:
            for item in codes_module.find_codes(temp_path):
                if "QR" in str(item.get("format", "")).upper():
                    qr_text = item.get("text", "")
                    break
        fields = doc_fields.extract_fields(text, qr_text)
        found_codes = codes_module.check_text(text)
    finally:
        document_io.drop_temp(temp_path)
    duration = time.perf_counter() - started
    return {
        "text_len": len(text),
        "needs_ocr": needs_ocr,
        "duration": duration,
        "fields": {key: value.get("value") for key, value in fields.items()
                   if value.get("value") is not None},
        "codes": found_codes,
    }


def verdict_is_valid(item):
    verdict = (item.get("verdict") or "").lower()
    return "не сходится" not in verdict and "не верн" not in verdict


def _prf(tp, fp, fn):
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return precision, recall, f1


def field_counts(gt_fields, predicted_fields):
    counts = {field: {"tp": 0, "fp": 0, "fn": 0} for field in FIELD_NAMES}
    for field in FIELD_NAMES:
        expected = gt_fields.get(field, {}).get("value") if isinstance(gt_fields.get(field), dict) else gt_fields.get(field)
        got = predicted_fields.get(field)
        exp_norm = normalize_value(field, expected)
        got_norm = normalize_value(field, got)
        if exp_norm is not None and got_norm is not None:
            if exp_norm == got_norm:
                counts[field]["tp"] += 1
            else:
                counts[field]["fp"] += 1
                counts[field]["fn"] += 1
        elif exp_norm is not None:
            counts[field]["fn"] += 1
        elif got_norm is not None:
            counts[field]["fp"] += 1
    return counts


def summarize_field_counts(items):
    micro_tp = sum(stat["tp"] for counts in items for stat in counts.values())
    micro_fp = sum(stat["fp"] for counts in items for stat in counts.values())
    micro_fn = sum(stat["fn"] for counts in items for stat in counts.values())
    micro = _prf(micro_tp, micro_fp, micro_fn)
    per_field = {}
    for field in FIELD_NAMES:
        tp = sum(counts[field]["tp"] for counts in items)
        fp = sum(counts[field]["fp"] for counts in items)
        fn = sum(counts[field]["fn"] for counts in items)
        if tp + fp + fn:
            per_field[field] = _prf(tp, fp, fn)
    if per_field:
        macro = tuple(sum(value[index] for value in per_field.values()) / len(per_field)
                      for index in range(3))
    else:
        macro = (0.0, 0.0, 0.0)
    return {
        "micro": micro, "macro": macro,
        "counts": (micro_tp, micro_fp, micro_fn),
        "per_field": per_field,
    }


def evaluate_codes(gt, predicted_codes):
    expected = {(item["code"], item["value"]): bool(item["valid"]) for item in gt.get("codes", [])}
    found = {(item.get("code"), item.get("value")): verdict_is_valid(item)
             for item in predicted_codes}
    false_positive = 0
    false_negative = 0
    for key, expected_valid in expected.items():
        if key not in found:
            false_negative += 1
        elif found[key] != expected_valid:
            if found[key]:
                false_positive += 1
            else:
                false_negative += 1
    for key in found:
        if key not in expected:
            false_positive += 1
    return false_positive, false_negative


def percentile(values, share):
    if not values:
        return 0.0
    ordered = sorted(values)
    index = min(len(ordered) - 1, max(0, math.ceil(share * len(ordered)) - 1))
    return ordered[index]


def run(corpus=CORPUS, decode_codes=True):
    manifest = json.loads((corpus / "manifest.json").read_text(encoding="utf-8"))
    group_counts = {}
    code_docs = 0
    code_docs_ok = 0
    code_fp = 0
    code_fn = 0
    rejected_ok = 0
    rejected_total = 0
    reject_mismatches = []
    latencies = []
    docs_measured = 0
    docs_failed = 0
    for item in manifest["documents"]:
        path = corpus / item["file"]
        gt_path = corpus / "ground_truth" / (item["doc_id"] + ".json")
        gt = json.loads(gt_path.read_text(encoding="utf-8"))
        if item.get("outcome") == "reject":
            rejected_total += 1
            try:
                extract(path, decode_codes=decode_codes)
            except document_io.DocumentError as problem:
                if problem.code == gt.get("expected_error"):
                    rejected_ok += 1
                else:
                    reject_mismatches.append((item["doc_id"], problem.code,
                                              gt.get("expected_error")))
            except Exception as problem:      # noqa: BLE001
                reject_mismatches.append((item["doc_id"], type(problem).__name__,
                                          gt.get("expected_error")))
            continue
        try:
            result = extract(path, decode_codes=decode_codes)
        except Exception as problem:          # noqa: BLE001
            docs_failed += 1
            print("Не измерился %s: %s" % (item["doc_id"], problem))
            continue
        docs_measured += 1
        latencies.append(result["duration"])
        group = gt.get("group", "text")
        group_counts.setdefault(group, []).append(field_counts(gt.get("fields") or {}, result["fields"]))
        if gt.get("codes"):
            code_docs += 1
            fp, fn = evaluate_codes(gt, result["codes"])
            code_fp += fp
            code_fn += fn
            if fp == 0 and fn == 0:
                code_docs_ok += 1
    report = {
        "corpus": str(corpus), "measured_docs": docs_measured,
        "failed_docs": docs_failed,
        "fields": {group: summarize_field_counts(items)
                   for group, items in group_counts.items()},
        "codes": {"documents": code_docs, "all_correct": code_docs_ok,
                  "false_positives": code_fp, "false_negatives": code_fn},
        "rejects": {"total": rejected_total, "correct": rejected_ok,
                    "mismatches": reject_mismatches},
        "latency": {"median": statistics.median(latencies) if latencies else None,
                    "p95": percentile(latencies, 0.95) if latencies else None},
        "tesseract": recognition.has_tesseract(),
    }
    return report


def environment_text():
    parts = [platform.platform(), "Python " + platform.python_version()]
    try:
        import streamlit
        parts.append("Streamlit " + streamlit.__version__)
    except Exception:      # noqa: BLE001
        pass
    try:
        import pymupdf
        parts.append("pymupdf " + getattr(pymupdf, "__version__", "?"))
    except Exception:      # noqa: BLE001
        pass
    try:
        import cv2
        parts.append("OpenCV " + cv2.__version__)
    except Exception:      # noqa: BLE001
        pass
    cpu = os.environ.get("PROCESSOR_IDENTIFIER") or platform.processor() or "?"
    parts.append("CPU " + cpu)
    try:
        import psutil
        parts.append("RAM %.1f ГБ" % (psutil.virtual_memory().total / 1024 ** 3))
    except Exception:      # noqa: BLE001
        pass
    parts.append("Tesseract " + (recognition.tesseract_path() or "нет"))
    return "; ".join(parts)


def to_markdown(report, status="измерено"):
    lines = [
        "# Метрики качества — %s" % date.today().isoformat(),
        "",
        "status: %s" % status,
        "",
        "Корпус: `%s`" % report.get("corpus", ""),
        "Окружение: %s" % environment_text(),
        "Измерено документов: %s; не измерилось: %s." % (
            report.get("measured_docs", 0), report.get("failed_docs", 0)),
        "",
        "## Извлечение полей",
        "",
        "| Тип | Micro P | Micro R | Micro F1 | Macro P | Macro R | Macro F1 | TP/FP/FN |",
        "|---|---:|---:|---:|---:|---:|---:|---|",
    ]
    for group in CHECK_GROUPS:
        data = (report.get("fields") or {}).get(group)
        if not data:
            continue
        micro, macro = data["micro"], data["macro"]
        tp, fp, fn = data["counts"]
        lines.append("| %s | %.3f | %.3f | %.3f | %.3f | %.3f | %.3f | %d/%d/%d |"
                     % (group, micro[0], micro[1], micro[2], macro[0], macro[1], macro[2], tp, fp, fn))
    codes = report.get("codes", {})
    rejects = report.get("rejects", {})
    latency = report.get("latency", {})
    lines += [
        "",
        "## Реквизиты и отказы",
        "",
        "Документов с кодами: %s; все коды проверены верно: %s; "
        "ложноположительных: %s; ложноотрицательных: %s."
        % (codes.get("documents", 0), codes.get("all_correct", 0),
           codes.get("false_positives", 0), codes.get("false_negatives", 0)),
        "Отказы: верно %s из %s." % (rejects.get("correct", 0), rejects.get("total", 0)),
        "",
        "## Задержка",
        "",
        "Медиана: %s с; p95: %s с (один последовательный прогон)." % (
            "—" if latency.get("median") is None else "%.3f" % latency["median"],
            "—" if latency.get("p95") is None else "%.3f" % latency["p95"]),
        "",
        "Холодный и тёплый запуск требуют отдельного замера; значения не выдумываются.",
        "",
        "## Нормативные ссылки и неподтверждённые утверждения",
        "",
        "Ручная разметка 20.12.2026: 10 ответов, разметчик один (второй не привлекался),",
        "согласие не рассчитывалось. Подробности и числа —",
        "`docs/metrics/manual-annotation-2026-12-19.md`, правила —",
        "`docs/metrics/annotation-guide.md` (раздел 9).",
        "",
    ]
    return "\n".join(lines).rstrip() + "\n"


def template_markdown():
    return "\n".join([
        "# Метрики качества — %s" % date.today().isoformat(),
        "",
        "status: ожидает измерения",
        "",
        "Замер ещё не выполнялся. Запуск:",
        "",
        "```bat",
        ".venv\\Scripts\\python.exe tools\\metrics.py",
        "```",
        "",
        "Пока цифр нет — не подставлять «примерные». Сначала прогон, потом отчёт.",
        "Рубрика ручной разметки: `docs/metrics/annotation-guide.md`.",
        "",
    ])


def main():
    REPORTS.mkdir(parents=True, exist_ok=True)
    try:
        report = run()
        text = to_markdown(report)
    except Exception as problem:              # noqa: BLE001
        print("Замер не выполнен:", problem)
        text = template_markdown()
    target = REPORTS / ("report-%s.md" % date.today().isoformat())
    target.write_text(text, encoding="utf-8")
    print(text)
    print("Сохранено:", target)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
