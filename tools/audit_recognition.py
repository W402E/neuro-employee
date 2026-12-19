# -*- coding: utf-8 -*-
"""Автоматический срез: где поля и коды разошлись с эталоном.

Это не ручная разметка. Скрипт показывает, какие документы и поля человеку
нужно посмотреть глазами: что пропущено, что найдено неверно, сколько кодов
не дочитано. Вход — синтетический корпус tests/corpus.

Запуск: .venv\\Scripts\\python.exe tools\\audit_recognition.py
"""
from __future__ import annotations

import json
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools import metrics                  # noqa: E402

OUT_JSON = ROOT / "docs" / "metrics" / ("recognition-audit-%s.json" % date.today().isoformat())
OUT_MD = ROOT / "docs" / "metrics" / ("recognition-audit-%s.md" % date.today().isoformat())


def expected_fields(gt):
    result = {}
    for key, value in (gt.get("fields") or {}).items():
        if isinstance(value, dict):
            result[key] = value.get("value")
        else:
            result[key] = value
    return result


def field_compare(gt_fields, predicted):
    rows = []
    for field in metrics.FIELD_NAMES:
        expected = metrics.normalize_value(field, gt_fields.get(field))
        got = metrics.normalize_value(field, predicted.get(field))
        if expected is None and got is None:
            continue
        if expected is not None and got is not None:
            status = "ok" if expected == got else "wrong"
        elif expected is not None:
            status = "missing"
        else:
            status = "extra"
        rows.append({"field": field, "expected": gt_fields.get(field),
                     "got": predicted.get(field), "status": status})
    return rows


def code_compare(gt_codes, found_codes):
    expected = {(item["code"], item["value"]): bool(item["valid"]) for item in gt_codes}
    found = {(item.get("code"), item.get("value")): metrics.verdict_is_valid(item)
             for item in found_codes}
    false_positive = []
    false_negative = []
    for key, expected_valid in expected.items():
        if key not in found:
            false_negative.append({"code": key[0], "value": key[1], "why": "не найден"})
        elif found[key] != expected_valid:
            if found[key]:
                false_positive.append({"code": key[0], "value": key[1], "why": "сказано «верно»"})
            else:
                false_negative.append({"code": key[0], "value": key[1], "why": "сказано «неверно»"})
    for key in found:
        if key not in expected:
            false_positive.append({"code": key[0], "value": key[1], "why": "лишний"})
    return false_positive, false_negative


def main() -> int:
    manifest = json.loads((metrics.CORPUS / "manifest.json").read_text(encoding="utf-8"))
    documents = []
    totals = {"fields_expected": 0, "fields_found": 0, "fields_missing": 0,
              "fields_wrong": 0, "fields_extra": 0,
              "codes_expected": 0, "codes_found": 0,
              "codes_false_positive": 0, "codes_false_negative": 0}
    for item in manifest["documents"]:
        gt = json.loads((metrics.CORPUS / "ground_truth" /
                         (item["doc_id"] + ".json")).read_text(encoding="utf-8"))
        if item.get("outcome") == "reject":
            continue
        result = metrics.extract(metrics.CORPUS / item["file"])
        gt_fields = expected_fields(gt)
        field_rows = field_compare(gt_fields, result["fields"])
        false_positive, false_negative = code_compare(gt.get("codes") or [], result["codes"])
        counts = {
            "expected": len(gt_fields),
            "found": sum(1 for row in field_rows if row["status"] != "missing"),
            "missing": sum(1 for row in field_rows if row["status"] == "missing"),
            "wrong": sum(1 for row in field_rows if row["status"] == "wrong"),
            "extra": sum(1 for row in field_rows if row["status"] == "extra"),
            "codes_expected": len(gt.get("codes") or []),
            "codes_found": len(result["codes"]),
            "codes_false_positive": len(false_positive),
            "codes_false_negative": len(false_negative),
        }
        totals["fields_expected"] += counts["expected"]
        totals["fields_found"] += counts["found"]
        totals["fields_missing"] += counts["missing"]
        totals["fields_wrong"] += counts["wrong"]
        totals["fields_extra"] += counts["extra"]
        totals["codes_expected"] += counts["codes_expected"]
        totals["codes_found"] += counts["codes_found"]
        totals["codes_false_positive"] += counts["codes_false_positive"]
        totals["codes_false_negative"] += counts["codes_false_negative"]
        documents.append({
            "doc_id": item["doc_id"],
            "category": item.get("category", ""),
            "group": item.get("group", ""),
            "fields": field_rows,
            "counts": counts,
            "codes": {
                "expected": gt.get("codes") or [],
                "found": result["codes"],
                "false_positive": false_positive,
                "false_negative": false_negative,
            },
        })
        print("%s: полей %d/%d, пропущено %d, неверно %d; кодов %d/%d, ЛП %d, ЛО %d"
              % (item["doc_id"], counts["found"], counts["expected"],
                 counts["missing"], counts["wrong"], counts["codes_found"],
                 counts["codes_expected"], counts["codes_false_positive"],
                 counts["codes_false_negative"]), flush=True)
    payload = {"date": date.today().isoformat(), "corpus": str(metrics.CORPUS),
               "documents": documents, "totals": totals}
    OUT_JSON.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    lines = [
        "# Где смотреть руками: поля и коды — %s" % payload["date"],
        "",
        "Это автоматический срез, не ручная разметка. Он показывает, где система "
        "разошлась с эталоном; решать, ошибка ли это распознавания или границы "
        "метода, должен человек.",
        "",
        "Корпус: `%s`; документов: %d." % (payload["corpus"], len(documents)),
        "",
        "## Итог",
        "",
        "| Показатель | Число |",
        "|---|---:|",
        "| Полей в эталоне | %d |" % totals["fields_expected"],
        "| Полей найдено | %d |" % totals["fields_found"],
        "| Пропущено полей | %d |" % totals["fields_missing"],
        "| Найдено неверно | %d |" % totals["fields_wrong"],
        "| Лишних полей | %d |" % totals["fields_extra"],
        "| Кодов в эталоне | %d |" % totals["codes_expected"],
        "| Кодов найдено | %d |" % totals["codes_found"],
        "| Кодов: ложных срабатываний | %d |" % totals["codes_false_positive"],
        "| Кодов: пропущено | %d |" % totals["codes_false_negative"],
        "",
        "## Документы: где есть пропуски или несовпадения",
        "",
        "| Документ | Группа | Полей найдено/всего | Пропущено | Неверно | Кодов: ЛП | Кодов: ЛО |",
        "|---|---|---:|---:|---:|---:|---:|",
    ]
    for item in documents:
        counts = item["counts"]
        if (counts["missing"] or counts["wrong"] or counts["extra"]
                or counts["codes_false_positive"] or counts["codes_false_negative"]):
            lines.append("| %s | %s | %d/%d | %d | %d | %d | %d |"
                         % (item["doc_id"], item["group"], counts["found"],
                            counts["expected"], counts["missing"], counts["wrong"],
                            counts["codes_false_positive"], counts["codes_false_negative"]))
    lines += ["", "## Что именно пропущено", ""]
    for item in documents:
        missing = [row for row in item["fields"] if row["status"] == "missing"]
        wrong = [row for row in item["fields"] if row["status"] == "wrong"]
        if missing or wrong:
            lines.append("### %s" % item["doc_id"])
            if missing:
                lines.append("Пропущено: %s." % ", ".join(row["field"] for row in missing))
            for row in wrong:
                lines.append("Неверно: `%s` — в эталоне `%s`, найдено `%s`."
                             % (row["field"], row["expected"], row["got"]))
            lines.append("")
    lines += ["## Коды: что не дочитано", ""]
    for item in documents:
        false_negative = item["codes"]["false_negative"]
        false_positive = item["codes"]["false_positive"]
        if false_negative or false_positive:
            lines.append("### %s" % item["doc_id"])
            if false_negative:
                lines.append("Пропущено: %s." % "; ".join(
                    "%s %s (%s)" % (row["code"], row["value"], row["why"])
                    for row in false_negative))
            if false_positive:
                lines.append("Ложное срабатывание: %s." % "; ".join(
                    "%s %s (%s)" % (row["code"], row["value"], row["why"])
                    for row in false_positive))
            lines.append("")
    lines += [
        "## Ограничения",
        "",
        "* Это срез на синтетическом корпусе; он не заменяет ручную проверку реальных документов.",
        "* В `ground_truth` нет координат `bbox`: по этому файлу нельзя доказать, что поле "
        "нечитаемо на снимке, а не пропущено правилом. Для ответа нужно смотреть сам документ.",
        "* Коды считаются по паре «код — значение»; если OCR прочитал цифру неверно, "
        "это попадёт в пропуск или несовпадение.",
        "",
        "Полные данные — `docs/metrics/recognition-audit-%s.json`." % payload["date"],
        "",
    ]
    OUT_MD.write_text("\n".join(lines), encoding="utf-8")
    print("Сохранено:", OUT_JSON)
    print("Сохранено:", OUT_MD)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
