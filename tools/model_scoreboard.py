# -*- coding: utf-8 -*-
r"""Лидерборд моделей и Tesseract по сохранённым сводкам вырезов.

Читает только JSON-сводки (`summary_*.json`), модели не вызывает. Одна команда
пересобирает Markdown-таблицу. В таблицу идут идентификаторы, счётчики, доли и
время; значения, поля и текст подсказок не выводятся.

Команда:
    .venv\Scripts\python.exe tools\model_scoreboard.py
"""
from __future__ import annotations

import argparse
import json
import statistics
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

SOURCE = ROOT / "tests" / "corpus_local" / "vision-crops-2026-12-21"
OUTPUT = ROOT / "docs" / "metrics" / "model-leaderboard.md"
MANUAL = ROOT / "docs" / "metrics" / "model-leaderboard-manual.json"
PHOTO = "photo_06"
PROMPT_IDS = {
    "margin": "P0",
    "qwen_context": "P0",
    "gemma3": "P0",
    "gemma_context": "P0",
    "consensus_qwen": "P1",
    "consensus_qwen_context": "P1",
    "qwen3vl4b": "P1",
    "qwen3vl4binstruct": "P1",
    "gigachat": "P1",
    "gigachat_p2": "P2",
    "consensus_gemma": "P2",
    "consensus_gemma_context": "P2",
}
FALLBACK_MODELS = {"margin": "qwen2.5vl:3b"}
DEFAULT_DATE = "22.12.2026"


def _read(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _ratio(value):
    return None if value is None else float(value)


def _error(precision):
    return None if precision is None else 1.0 - precision


def _file_date(path):
    return datetime.fromtimestamp(Path(path).stat().st_mtime).strftime("%d.%m.%Y")


def _single_row(path, data, photo):
    variant = str(data.get("variant") or Path(path).stem.removeprefix("summary_"))
    vlm = data.get("vlm") or {}
    rows = vlm.get("rows") or {}
    unique = vlm.get("unique") or {}
    prompt = PROMPT_IDS.get(variant, "—")
    model = str(data.get("model") or FALLBACK_MODELS.get(variant) or "—")
    note = str(data.get("note") or "")
    if variant == "qwen3vl4b":
        parts = []
        if data.get("num_predict"):
            parts.append("лимит %s" % data["num_predict"])
        errors = (data.get("vlm_statuses") or {}).get("error", 0)
        if errors:
            parts.append("ошибок %s" % errors)
        note = "thinking" + ("; " + "; ".join(parts) if parts else "")
    return {
        "kind": "single",
        "model": model,
        "prompt": prompt,
        "context": "да" if data.get("sheet_context") else "нет",
        "photo": photo,
        "numeric_rows": rows.get("rows"),
        "confirmed": None,
        "recall": _ratio(unique.get("recall")),
        "precision": _ratio(unique.get("precision")),
        "exact_rows": (data.get("exact_rows") or {}).get("vlm"),
        "unique_matched": unique.get("matched"),
        "unique_reference": unique.get("reference"),
        "median_seconds": data.get("vlm_median_seconds"),
        "date": _file_date(path),
        "source": Path(path).name,
        "note": note,
        "_variant": variant,
    }


def _consensus_row(path, data, photo):
    unique = data.get("unique") or {}
    variants = [str(data.get("variant_a") or ""), str(data.get("variant_b") or "")]
    has_context = any("_context" in variant for variant in variants)
    return {
        "kind": "consensus",
        "model": "консенсус",
        "prompt": "P1+P2",
        "context": "да" if has_context else "нет",
        "photo": photo,
        "numeric_rows": data.get("numeric_rows"),
        "confirmed": data.get("confirmed_rows"),
        "recall": _ratio(unique.get("recall")),
        "precision": _ratio(unique.get("precision")),
        "exact_rows": data.get("correct_confirmed_rows"),
        "unique_matched": unique.get("matched"),
        "unique_reference": unique.get("reference"),
        "median_seconds": None,
        "date": _file_date(path),
        "source": Path(path).name,
        "_variant": "",
    }


def _tess_row(path, data, photo, tool, key, digits=False):
    metric = data.get(key) or {}
    rows = metric.get("rows") or {}
    unique = metric.get("unique") or {}
    if digits:
        median = _digits_median(Path(path).parent / "run",
                                str(data.get("variant") or ""))
    else:
        values = [item.get("tess_seconds") for item in data.get("row_records") or []
                  if item.get("tess_seconds") is not None]
        median = statistics.median(values) if values else None
    return {
        "kind": "tesseract",
        "model": tool,
        "prompt": "—",
        "context": "—",
        "photo": photo,
        "numeric_rows": rows.get("rows"),
        "confirmed": None,
        "recall": _ratio(unique.get("recall")),
        "precision": _ratio(unique.get("precision")),
        "exact_rows": (data.get("exact_rows") or {}).get(key),
        "unique_matched": unique.get("matched"),
        "unique_reference": unique.get("reference"),
        "median_seconds": median,
        "date": _file_date(path),
        "source": Path(path).name,
        "_variant": str(data.get("variant") or ""),
    }


def _digits_median(run_dir, variant):
    folder = Path(run_dir)
    values = []
    for path in sorted(folder.glob("tess_digits_%s_row_*.json" % variant)):
        item = _read(path) or {}
        if item.get("seconds") is not None:
            values.append(item["seconds"])
    return statistics.median(values) if values else None


def _key(row):
    return (row["kind"], row["model"], row["prompt"], row["context"], row["photo"])


def _manual_row(item, photo):
    """Ручная строка-ориентир: внешний сервис или замер, которого нет в сводках."""
    if not isinstance(item, dict) or not item.get("model"):
        return None
    if item.get("photo") and item.get("photo") != photo:
        return None
    return {
        "kind": str(item.get("kind") or "external"),
        "model": str(item["model"]),
        "prompt": str(item.get("prompt") or "—"),
        "context": str(item.get("context") or "—"),
        "photo": photo,
        "numeric_rows": item.get("numeric_rows"),
        "confirmed": item.get("confirmed"),
        "recall": _ratio(item.get("recall")),
        "precision": _ratio(item.get("precision")),
        "exact_rows": item.get("exact_rows"),
        "unique_matched": item.get("unique_matched"),
        "unique_reference": item.get("unique_reference"),
        "median_seconds": item.get("median_seconds"),
        "date": str(item.get("date") or "—"),
        "source": str(item.get("source") or ""),
        "note": str(item.get("note") or ""),
    }


def collect(source_dir, photo=PHOTO, manual=None):
    """Собрать строки из summary_*.json и ручного файла-ориентира."""
    source_dir = Path(source_dir)
    summaries = []
    for path in sorted(source_dir.glob("summary*.json")):
        data = _read(path)
        if not isinstance(data, dict) or "rows" not in data:
            continue
        summaries.append((path, data))

    best = {}
    for path, data in summaries:
        if data.get("kind") == "vision-consensus":
            row = _consensus_row(path, data, photo)
        elif "vlm" in data:
            row = _single_row(path, data, photo)
        else:
            continue
        key = _key(row)
        if key not in best or Path(path).stat().st_mtime > Path(best[key]["_path"]).stat().st_mtime:
            row["_path"] = path
            best[key] = row

    rows = list(best.values())
    tess_sources = [(path, data) for path, data in summaries
                    if "tess" in data and "tess_digits" in data]
    if tess_sources:
        path, data = min(tess_sources,
                         key=lambda item: Path(item[0]).stat().st_mtime)
        rows.append(_tess_row(path, data, photo, "Tesseract PSM6", "tess"))
        rows.append(_tess_row(path, data, photo, "Tesseract цифры", "tess_digits",
                              digits=True))
    if manual:
        manual_rows = _read(manual)
        if isinstance(manual_rows, list):
            for item in manual_rows:
                row = _manual_row(item, photo)
                if row is not None:
                    rows.append(row)
    return rows


def _num(value):
    return "—" if value is None else ("%.3f" % value).replace(".", ",")


def _percent(value):
    return "—" if value is None else ("%.1f%%" % (value * 100)).replace(".", ",")


def _seconds(value):
    return "—" if value is None else ("%.1f с" % value).replace(".", ",")


def _integer(value):
    return "—" if value is None else str(value)


def _unique(row):
    if row.get("unique_matched") is None or row.get("unique_reference") is None:
        return "—"
    return "%d / %d" % (row["unique_matched"], row["unique_reference"])


def _table(rows):
    lines = [
        "| Модель / инструмент | Промпт | Контекст | Фото | Строк с числами | "
        "Подтверждено | Полнота | Точность | Ошибок (1 − точность) | "
        "Полностью верных строк | Уникальных чисел | Медиана вызова | Дата | "
        "Примечание |",
        "|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|",
    ]
    for row in rows:
        lines.append(
            "| %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s | %s |" % (
                row["model"], row["prompt"], row["context"], row["photo"],
                _integer(row["numeric_rows"]), _integer(row["confirmed"]),
                _num(row["recall"]), _num(row["precision"]),
                _percent(_error(row["precision"])), _integer(row["exact_rows"]),
                _unique(row), _seconds(row["median_seconds"]), row["date"],
                row.get("note") or "—",
            ))
    return lines


def _leaders(rows):
    models = [row for row in rows if row["kind"] != "tesseract"]
    local = [row for row in models if row["kind"] in ("single", "consensus")]
    external = [row for row in models if row["kind"] == "external"]
    lines = []
    if local:
        best_exact = max((row["exact_rows"] or 0) for row in local)
        by_exact = [row for row in local if (row["exact_rows"] or 0) == best_exact]
        names = "; ".join(
            "%s %s, контекст %s" % (row["model"], row["prompt"], row["context"])
            for row in by_exact)
        lines.append("Среди локальных строк больше всего полностью верных строк — "
                     "**%d из %s**: %s." % (
                         best_exact, by_exact[0]["numeric_rows"], names))
    for row in external:
        lines.append("Внешний ориентир (целая страница) — **%s**: **%s из %s** "
                     "полностью верных строк, точность прочитанных чисел **%s**. %s" % (
                         row["model"], _integer(row["exact_rows"]),
                         _integer(row["numeric_rows"]), _num(row["precision"]),
                         row.get("note") or ""))
    singles = [row for row in local if row["kind"] == "single"]
    if singles:
        best_precision = max((row["precision"] or 0) for row in singles)
        by_precision = [row for row in singles if (row["precision"] or 0) == best_precision]
        names = "; ".join(
            "%s %s, контекст %s" % (row["model"], row["prompt"], row["context"])
            for row in by_precision)
        lines.append("Лучшая точность среди одиночных моделей — **%s**: %s." % (
            _num(best_precision), names))
    consensus = [row for row in models if row["kind"] == "consensus"]
    for row in consensus:
        if row["confirmed"] is not None:
            lines.append(
                "Консенсус (контекст %s): подтверждено **%s из %s**, верно **%s**, "
                "точность прочитанных чисел **%s**." % (
                    row["context"], row["confirmed"], row["numeric_rows"],
                    row["exact_rows"], _num(row["precision"])))
    tesseract = [row for row in rows if row["kind"] == "tesseract"]
    if tesseract:
        short = {"Tesseract PSM6": "PSM6", "Tesseract цифры": "цифры"}
        parts = ["%s — верных строк %s, чисел %s" % (
            short.get(row["model"], row["model"]),
            _integer(row["exact_rows"]), _unique(row))
            for row in tesseract]
        lines.append("Tesseract: " + "; ".join(parts) + ".")
    return lines


def render(rows, photo=PHOTO, as_of=None):
    as_of = as_of or datetime.now().strftime("%d.%m.%Y")
    ordered = sorted(rows, key=lambda row: (
        row["kind"] == "tesseract",
        -(row["exact_rows"] or 0),
        -(row["precision"] or 0),
        row["model"], row["prompt"], row["context"],
    ))
    lines = [
        "# Лидерборд распознавания — %s" % photo,
        "",
        "Собрано: %s. Источник — сохранённые сводки `summary_*.json` и ручной файл "
        "ориентиров; модели не вызывались. Пересборка одной командой:" % as_of,
        "",
        "```bat",
        r".venv\Scripts\python.exe tools\model_scoreboard.py",
        "```",
        "",
        "## Таблица",
        "",
    ]
    lines.extend(_table(ordered))
    lines += [
        "",
        "## Что видно",
        "",
    ]
    lines.extend("* " + item for item in _leaders(ordered))
    lines += [
        "",
        "## Как считалось",
        "",
        "* **P0** — базовый одиночный промпт; **P1** — qwen «число»; **P2** — gemma "
        "«поле». У консенсуса P1+P2.",
        "* **Полнота** — доля уникальных эталонных чисел, найденных инструментом; "
        "**точность** — доля верных среди прочитанных уникальных чисел; "
        "**ошибок** = 1 − точность.",
        "* **Полностью верных строк** — строки с числами, где набор чисел совпал "
        "с эталоном; у консенсуса — только среди подтверждённых строк.",
        "* **Подтверждено** — для консенсуса: сколько строк прошли сверку двух "
        "моделей; у одиночных моделей и Tesseract прочерк.",
        "* **Медиана вызова** — по сохранённым секундам; у консенсуса своего "
        "вызова нет (два вызова моделей), поэтому прочерк.",
        "* **Tesseract** смысловой контекст не использует; в таблице один замер "
        "на фото, время — по сохранённым кэшам вызовов.",
        "* **Внешний ориентир** — ручная строка из "
        "`docs/metrics/model-leaderboard-manual.json`; это не вызов приложения, "
        "данные взяты из сохранённого текста пользователя. Внешняя строка — по "
        "целой странице; локальные строки — по вырезам, если в примечании не указано "
        "иное; это ориентир, а не тот же вход.",
        "* В отчёт не входят значения, названия полей, примечания и имена.",
        "",
        "## Границы",
        "",
        "* Один эталон (`%s`), 30 строк с числами; это замер, а не гарантия." % photo,
        "* Модели запускались по одной; на одном эталоне контекст помог qwen и "
        "консенсусу, у gemma результат смешанный.",
        "* Сравниваются числа, а не привязка числа к полю; повторяемость не "
        "заменяет эталон.",
        "",
        "## Источники",
        "",
    ]
    sources = []
    for row in ordered:
        name = row.get("source") or ""
        if name and name not in sources:
            sources.append(name)
    lines.extend("* `%s`" % name for name in sources)
    lines.append("")
    return "\n".join(lines)


def build(source_dir=SOURCE, output=OUTPUT, photo=PHOTO, as_of=None, manual=MANUAL):
    rows = collect(source_dir, photo=photo, manual=manual)
    target = Path(output)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(render(rows, photo=photo, as_of=as_of), encoding="utf-8")
    return rows, target


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", default=str(SOURCE))
    parser.add_argument("--output", default=str(OUTPUT))
    parser.add_argument("--photo", default=PHOTO)
    parser.add_argument("--manual", default=str(MANUAL),
                        help="JSON ручных строк-ориентиров; пустая строка — без них")
    parser.add_argument("--as-of", default="")
    args = parser.parse_args(argv)
    rows, target = build(source_dir=args.source, output=args.output,
                         photo=args.photo, as_of=args.as_of or None,
                         manual=args.manual or None)
    print("лидерборд: %s; строк: %d" % (target, len(rows)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
