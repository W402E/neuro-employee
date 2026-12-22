# -*- coding: utf-8 -*-
r"""Сверка двух видящих моделей по сохранённым ответам на вырезы.

Модели отвечают независимо и разными промптами; здесь только код:
нормализованные числа обеих моделей сравниваются между собой.

Правило для строк с числами:
* обе модели дали одинаковый непустой набор чисел — «подтверждено»;
* наборы разошлись или обе пусты — «нужна проверка»;
* две одинаковые ошибки — «ложное подтверждение» (обе модели согласны,
  но эталон иной); строки без чисел в числовой замер не входят.

Скрипт не вызывает модели и не печатает значения. Сырые ответы и сводка
остаются в `tests/corpus_local/` (вне git).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.vision_reference_apply import extract_numbers  # noqa: E402

OUT = ROOT / "tests" / "corpus_local" / "vision-crops-2026-12-21"
REFERENCE = (ROOT / "tests" / "corpus_local" / "vision-reference-done" /
             "vision-reference-done-photo_06.json")
RUN_DIR = OUT / "run"
SUMMARY = OUT / "summary_consensus.json"
VARIANT_A = "consensus_qwen"
VARIANT_B = "consensus_gemma"
MODEL_A = "qwen2.5vl:3b"
MODEL_B = "gemma3:4b"


def _read_json(path):
    path = Path(path)
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def _numbers(text):
    return set(extract_numbers(text, strip_lists=True))


def _expected_numbers(text):
    return set(extract_numbers(text))


def _answer(run_dir, variant, row):
    path = Path(run_dir) / ("vlm_%s_row_%02d.json" % (variant, row))
    data = _read_json(path)
    if data is None:
        return {"present": False, "status": "missing", "text": ""}
    return {
        "present": True,
        "status": str(data.get("status") or "ok"),
        "text": str(data.get("text") or ""),
    }


def _metric(expected, observed):
    matched = len(expected & observed)
    return {
        "matched": matched,
        "reference": len(expected),
        "observed": len(observed),
        "missing": len(expected - observed),
        "extra": len(observed - expected),
        "recall": matched / len(expected) if expected else None,
        "precision": matched / len(observed) if observed else None,
    }


def compute(reference_rows, run_dir=RUN_DIR, variant_a=VARIANT_A,
            variant_b=VARIANT_B):
    records = []
    expected_union = set()
    confirmed_union = set()
    for number, row in enumerate(reference_rows, 1):
        expected = _expected_numbers(row.get("value"))
        a = _answer(run_dir, variant_a, number)
        b = _answer(run_dir, variant_b, number)
        a_numbers = _numbers(a["text"])
        b_numbers = _numbers(b["text"])
        agree = a_numbers == b_numbers
        if not expected:
            status = "not_scored"
            confirmed = False
            correct = False
            false_confirm = False
        elif agree and a_numbers:
            status = "confirmed"
            confirmed = True
            correct = a_numbers == expected
            false_confirm = not correct
        else:
            status = "check"
            confirmed = False
            correct = False
            false_confirm = False
        expected_union |= expected
        if confirmed:
            confirmed_union |= a_numbers
        records.append({
            "row": number,
            "expected_count": len(expected),
            "status": status,
            "confirmed": confirmed,
            "correct": correct,
            "false_confirm": false_confirm,
            "agree": agree,
            "a_empty": not a_numbers,
            "b_empty": not b_numbers,
            "a_status": a["status"],
            "b_status": b["status"],
        })
    numeric = [item for item in records if item["expected_count"]]
    confirmed = [item for item in numeric if item["confirmed"]]
    correct = [item for item in confirmed if item["correct"]]
    false_confirm = [item for item in confirmed if item["false_confirm"]]
    check = [item for item in numeric if not item["confirmed"]]
    return {
        "rows": len(records),
        "numeric_rows": len(numeric),
        "not_scored_rows": len(records) - len(numeric),
        "confirmed_rows": len(confirmed),
        "correct_confirmed_rows": len(correct),
        "false_confirm_rows": len(false_confirm),
        "check_rows": len(check),
        "coverage": len(confirmed) / len(numeric) if numeric else None,
        "precision_confirmed": len(correct) / len(confirmed) if confirmed else None,
        "strict_correct_rate": len(correct) / len(numeric) if numeric else None,
        "unique": _metric(expected_union, confirmed_union),
        "row_records": records,
        "confirmed_ids": [item["row"] for item in confirmed],
        "correct_ids": [item["row"] for item in correct],
        "false_confirm_ids": [item["row"] for item in false_confirm],
        "check_ids": [item["row"] for item in check],
    }


def _single(path):
    data = _read_json(path)
    if not data:
        return None
    vlm = data.get("vlm") or {}
    return {
        "model": data.get("model") or "",
        "rows": vlm.get("rows"),
        "unique": vlm.get("unique"),
        "exact_rows": data.get("exact_rows", {}).get("vlm"),
    }


def build(reference=REFERENCE, run_dir=RUN_DIR, variant_a=VARIANT_A,
          variant_b=VARIANT_B, output=SUMMARY, single_qwen=None,
          single_gemma=None):
    reference_rows = _read_json(reference)
    if reference_rows is None:
        raise FileNotFoundError("нет эталона: %s" % reference)
    result = compute(reference_rows, run_dir=run_dir, variant_a=variant_a,
                     variant_b=variant_b)
    result["kind"] = "vision-consensus"
    result["model_a"] = MODEL_A
    result["model_b"] = MODEL_B
    result["variant_a"] = variant_a
    result["variant_b"] = variant_b
    if single_qwen is None:
        single_qwen = OUT / "summary_margin.json"
    if single_gemma is None:
        single_gemma = OUT / "summary_gemma3.json"
    result["single_qwen"] = _single(single_qwen)
    result["single_gemma"] = _single(single_gemma)
    target = Path(output)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(result, ensure_ascii=False, indent=2),
                      encoding="utf-8")
    return result, target


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference", default=str(REFERENCE))
    parser.add_argument("--run-dir", default=str(RUN_DIR))
    parser.add_argument("--variant-a", default=VARIANT_A)
    parser.add_argument("--variant-b", default=VARIANT_B)
    parser.add_argument("--out", default=str(SUMMARY))
    parser.add_argument("--single-qwen", default=str(OUT / "summary_margin.json"))
    parser.add_argument("--single-gemma", default=str(OUT / "summary_gemma3.json"))
    args = parser.parse_args()
    result, target = build(
        reference=args.reference, run_dir=args.run_dir,
        variant_a=args.variant_a, variant_b=args.variant_b,
        output=args.out, single_qwen=args.single_qwen,
        single_gemma=args.single_gemma,
    )
    print("сводка: %s" % target)
    print("строк с числами: %d; подтверждено: %d; верно: %d; ложных: %d; на проверку: %d" % (
        result["numeric_rows"], result["confirmed_rows"],
        result["correct_confirmed_rows"], result["false_confirm_rows"],
        result["check_rows"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
