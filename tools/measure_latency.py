# -*- coding: utf-8 -*-
"""Холодный и тёплый замер задержки разбора 30 документов.

Холодный режим: каждый документ разбирается в отдельном новом процессе Python.
Тёплый режим: один процесс, после прогрева на трёх документах (text, scan, photo).

Задержка — время `tools.metrics.extract`: чтение файла, OCR (если нужен), QR,
поля правилами и проверка кодов. Ollama не участвует.

Запуск из корня проекта:
    .venv\\Scripts\\python.exe tools\\measure_latency.py
Результат:
    docs/metrics/latency-<дата>.json
    docs/metrics/latency-<дата>.md
"""
from __future__ import annotations

import json
import statistics
import subprocess
import sys
import time
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools import metrics                  # noqa: E402

CHILD_TIMEOUT = 300
WARMUP = 3


def measured_documents():
    manifest = json.loads((metrics.CORPUS / "manifest.json").read_text(encoding="utf-8"))
    return [item for item in manifest["documents"] if item.get("outcome") != "reject"]


def summary(values):
    values = sorted(float(value) for value in values)
    if not values:
        return {"n": 0, "median": None, "p95": None, "min": None, "max": None,
                "mean": None}
    return {
        "n": len(values),
        "median": round(statistics.median(values), 3),
        "p95": round(metrics.percentile(values, 0.95), 3),
        "min": round(min(values), 3),
        "max": round(max(values), 3),
        "mean": round(statistics.fmean(values), 3),
    }


def by_group(samples, key):
    groups = {}
    for item in samples:
        groups.setdefault(item.get("group", "?"), []).append(item[key])
    return {group: summary(values) for group, values in sorted(groups.items())}


def child_extract(relative_file):
    path = metrics.CORPUS / relative_file
    started = time.perf_counter()
    try:
        result = metrics.extract(path)
    finally:
        elapsed = time.perf_counter() - started
    print(json.dumps({"file": relative_file, "work": elapsed,
                      "text_len": result["text_len"],
                      "needs_ocr": result["needs_ocr"]}, ensure_ascii=False))


def cold_run(documents):
    samples = []
    errors = []
    for index, item in enumerate(documents, 1):
        command = [sys.executable, str(Path(__file__).resolve()), "--one", item["file"]]
        started = time.perf_counter()
        try:
            completed = subprocess.run(
                command, cwd=str(ROOT), capture_output=True, text=True,
                encoding="utf-8", errors="replace", timeout=CHILD_TIMEOUT,
            )
        except subprocess.TimeoutExpired:
            errors.append({"doc_id": item["doc_id"], "error": "таймаут %d с" % CHILD_TIMEOUT})
            print("  холодный %02d/%02d: таймаут" % (index, len(documents)), flush=True)
            continue
        wall = time.perf_counter() - started
        if completed.returncode != 0:
            errors.append({"doc_id": item["doc_id"],
                           "error": "код %d: %s" % (completed.returncode,
                                                    (completed.stderr or completed.stdout)[-800:])})
            print("  холодный %02d/%02d: ошибка" % (index, len(documents)), flush=True)
            continue
        try:
            result = json.loads(completed.stdout.strip())
        except Exception as problem:            # noqa: BLE001 — покажем, что не разобралось
            errors.append({"doc_id": item["doc_id"],
                           "error": "ответ не разобран (%s): %s"
                                    % (type(problem).__name__, completed.stdout[-800:])})
            continue
        samples.append({
            "doc_id": item["doc_id"],
            "group": item.get("group", "text"),
            "work": result["work"],
            "wall": wall,
            "text_len": result["text_len"],
            "needs_ocr": result["needs_ocr"],
        })
        print("  холодный %02d/%02d: разбор %.2f с, с запуском %.2f с"
              % (index, len(documents), result["work"], wall), flush=True)
    return samples, errors


def warm_run(documents):
    # Прогрев: по одному документу из каждой группы, чтобы поднять Tesseract,
    # библиотеки и файловый кэш. В результаты прогрева эти три документа не входят.
    seen = set()
    warmup = []
    for item in documents:
        group = item.get("group", "text")
        if group not in seen:
            seen.add(group)
            warmup.append(item)
        if len(warmup) >= WARMUP:
            break
    for item in warmup:
        metrics.extract(metrics.CORPUS / item["file"])

    samples = []
    errors = []
    for index, item in enumerate(documents, 1):
        started = time.perf_counter()
        try:
            result = metrics.extract(metrics.CORPUS / item["file"])
        except Exception as problem:              # noqa: BLE001 — один документ не роняет серию
            errors.append({"doc_id": item["doc_id"], "error": "%s: %s"
                           % (type(problem).__name__, problem)})
            print("  тёплый %02d/%02d: ошибка" % (index, len(documents)), flush=True)
            continue
        work = time.perf_counter() - started
        samples.append({
            "doc_id": item["doc_id"],
            "group": item.get("group", "text"),
            "work": work,
            "text_len": result["text_len"],
            "needs_ocr": result["needs_ocr"],
        })
        print("  тёплый %02d/%02d: %.2f с" % (index, len(documents), work), flush=True)
    return samples, errors


def to_markdown(payload):
    cold = payload["cold"]
    warm = payload["warm"]
    lines = [
        "# Задержка: холодный и тёплый запуск — %s" % payload["date"],
        "",
        "status: измерено",
        "",
        "Корпус: `%s`" % payload["corpus"],
        "Окружение: %s" % payload["environment"],
        "Документов: %d; каждый проверен в двух режимах; Ollama не участвовала."
        % payload["documents"],
        "",
        "## Итог",
        "",
        "| Режим | Что входит | Медиана, с | p95, с | Мин, с | Макс, с |",
        "|---|---|---:|---:|---:|---:|",
        "| Холодный, разбор | новый процесс Python на каждый документ; чтение, OCR, поля, коды | %.3f | %.3f | %.3f | %.3f |"
        % (cold["summary"]["median"], cold["summary"]["p95"],
           cold["summary"]["min"], cold["summary"]["max"]),
        "| Холодный, с запуском | то же + запуск Python, импорт модулей | %.3f | %.3f | %.3f | %.3f |"
        % (cold["wall_summary"]["median"], cold["wall_summary"]["p95"],
           cold["wall_summary"]["min"], cold["wall_summary"]["max"]),
        "| Тёплый, разбор | один процесс после прогрева на трёх документах | %.3f | %.3f | %.3f | %.3f |"
        % (warm["summary"]["median"], warm["summary"]["p95"],
           warm["summary"]["min"], warm["summary"]["max"]),
        "",
        "## По группам (время разбора, с)",
        "",
        "| Группа | Холодный: медиана / p95 | Тёплый: медиана / p95 | Документов |",
        "|---|---:|---:|---:|",
    ]
    for group in ("text", "scan", "photo"):
        cold_group = cold["groups"].get(group, {})
        warm_group = warm["groups"].get(group, {})
        if not cold_group and not warm_group:
            continue
        lines.append("| %s | %.3f / %.3f | %.3f / %.3f | %s |"
                     % (group,
                        cold_group.get("median") or 0, cold_group.get("p95") or 0,
                        warm_group.get("median") or 0, warm_group.get("p95") or 0,
                        cold_group.get("n") or warm_group.get("n") or 0))
    lines += [
        "",
        "## Что это значит",
        "",
        "**Холодный запуск** — когда приложение только открыли и первый документ идёт в новом "
        "процессе. Здесь видно, сколько стоит запуск Python и импорт библиотек. "
        "**Тёплый** — когда приложение уже открыто и человек загружает следующий документ.",
        "",
        "Числа — время разбора, а не скорость всей программы: интерфейс Streamlit, "
        "загрузка файла браузером и ответ модели по законам сюда не входят.",
        "",
        "## Как считали",
        "",
        "* Холодный: 30 отдельных процессов Python; каждый разбирает один документ; "
        "замер — от открытия файла до полей и кодов. Отдельно записано полное время "
        "с запуском процесса.",
        "* Тёплый: один процесс; перед замером прогрев на трёх документах (text, scan, photo); "
        "затем те же 30 документов.",
        "* Задержка — `tools.metrics.extract`: `read_document`, OCR при необходимости, QR, "
        "`doc_fields.extract_fields`, `codes.check_text`.",
        "* p95 — ближайший ранг (`tools.metrics.percentile`), без интерполяции.",
        "* Исключены 4 документа-отказа (`damaged`, `wrong_type`): они проверяются отдельно "
        "в метрике отказов.",
        "",
        "## Ограничения",
        "",
        "* Кэш операционной системы принудительно не сбрасывался (нет прав). "
        "Холодный режим — это новый процесс и пустые кэши процесса; файловый кэш ОС "
        "мог быть уже тёплым.",
        "* Один прогон; случайные колебания машины не усреднялись серией.",
        "* Модель Ollama в замер не входила: это задержка разбора документа, а не ответа "
        "по законам.",
        "* Корпус синтетический; на реальных фото и сканах время OCR будет другим.",
        "",
        "## Где числа",
        "",
        "Все 30 замеров по каждому режиму — в `docs/metrics/latency-%s.json`." % payload["date"],
        "",
    ]
    return "\n".join(lines)


def main() -> int:
    if "--one" in sys.argv:
        child_extract(sys.argv[sys.argv.index("--one") + 1])
        return 0

    documents = measured_documents()
    if len(documents) != 30:
        print("Ожидалось 30 измеряемых документов, найдено %d." % len(documents))
        return 1
    payload = {
        "date": date.today().isoformat(),
        "status": "измерено",
        "corpus": str(metrics.CORPUS),
        "environment": metrics.environment_text(),
        "documents": len(documents),
        "excluded_rejects": 4,
        "pipeline": "tools.metrics.extract: read_document + OCR if needed + QR + "
                    "doc_fields.extract_fields + codes.check_text",
        "ollama": "не участвовала",
        "method": {
            "cold": "30 отдельных процессов Python, по одному документу; "
                    "work — время разбора, wall — с запуском процесса",
            "warm": "один процесс; прогрев на 3 документах (text, scan, photo); "
                    "затем те же 30 документов",
            "percentile": "ближайший ранг, tools.metrics.percentile",
        },
    }
    print("Холодный режим: 30 новых процессов...", flush=True)
    cold_samples, cold_errors = cold_run(documents)
    payload["cold"] = {
        "samples": cold_samples,
        "errors": cold_errors,
        "summary": summary([item["work"] for item in cold_samples]),
        "wall_summary": summary([item["wall"] for item in cold_samples]),
        "groups": by_group(cold_samples, "work"),
    }
    print("Тёплый режим: один процесс после прогрева...", flush=True)
    warm_samples, warm_errors = warm_run(documents)
    payload["warm"] = {
        "samples": warm_samples,
        "errors": warm_errors,
        "summary": summary([item["work"] for item in warm_samples]),
        "groups": by_group(warm_samples, "work"),
    }
    metrics.REPORTS.mkdir(parents=True, exist_ok=True)
    target_json = metrics.REPORTS / ("latency-%s.json" % payload["date"])
    target_md = metrics.REPORTS / ("latency-%s.md" % payload["date"])
    target_json.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    target_md.write_text(to_markdown(payload), encoding="utf-8")
    print("Сохранено:", target_json)
    print("Сохранено:", target_md)
    return 0 if not cold_errors and not warm_errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
