# -*- coding: utf-8 -*-
"""ДВЕ КВИТАНЦИИ НА ОДНОМ ЛИСТЕ — этап 7.16.

Сравниваются строки почтовой квитанции (разбор `receipt_advocate`) и
расчётной квитанции (`receipt_estimate`). Код сверяет объём, тариф и сумму
по услуге; для горячей воды — по компонентам «вода» и «тепло». Статусы:
«совпадает», «расхождение», «не проверено». Числа считает код, не модель.
"""
from __future__ import annotations

from collections import Counter

import receipt_advocate as ra
import receipt_estimate as estimate

TOLERANCE = 0.02
VOLUME_TOLERANCE = 0.01
MATCH = "совпадает"
DIFF = "расхождение"
CHECK = "не проверено"


def _service_key(row, generated=False):
    if generated and row.get("service"):
        return str(row["service"])
    return ra._service_key(row.get("name")) or ra.UNKNOWN


def _component(row, service, generated=False):
    if service != "горячая вода":
        return ""
    if generated:
        return str(row.get("component") or "")
    kind = ra._unit_kind(row.get("unit"))
    return {"volume": "вода", "тепло": "тепло"}.get(kind, "")


def _label(service, component):
    spec = estimate.SPECS.get(service)
    text = spec["label"] if spec else service
    if component:
        text += " — " + component
    return text


def _group(rows, generated):
    groups = {}
    for row in rows or []:
        service = _service_key(row, generated)
        component = _component(row, service, generated)
        key = (service, component)
        groups.setdefault(key, {"service": service, "component": component,
                                "rows": []})["rows"].append(row)
    return groups


def _unit(value):
    kind = ra._unit_kind(value)
    if kind == "volume":
        return "м³"
    if kind == "heat":
        return "Гкал"
    if kind == "electro":
        return "кВт·ч"
    if kind == "area":
        return "кв.м"
    return str(value or "")


def _side(group):
    if not group:
        return None
    rows = group["rows"]
    amounts = [row.get("amount") for row in rows if row.get("amount") is not None]
    volumes = [row.get("volume") for row in rows if row.get("volume") is not None]
    tariffs = [row.get("tariff") for row in rows if row.get("tariff") is not None]
    units = {_unit(row.get("unit")) for row in rows if row.get("unit")}
    unit = next(iter(units)) if len(units) == 1 else ""
    volume = None
    if volumes and unit:
        volume = round(sum(float(value) for value in volumes), 3)
    tariff = None
    if tariffs and len(tariffs) == len(rows):
        first = float(tariffs[0])
        if all(abs(float(value) - first) <= TOLERANCE for value in tariffs):
            tariff = round(first, 4)
    return {
        "amount": round(sum(float(value) for value in amounts), 2) if amounts else None,
        "volume": volume,
        "tariff": tariff,
        "unit": unit,
        "rows": len(rows),
    }


def _fmt(value, digits=2):
    if value is None:
        return "—"
    return ("%." + str(digits) + "f") % float(value)


def _compare_side(postal, ours):
    problems = []
    severity = []
    if postal is None or ours is None:
        if postal is None:
            problems.append("только в расчётной")
        else:
            problems.append("только в почтовой")
        return DIFF, "; ".join(problems)

    for name, digits, tolerance, limit in (
            ("сумма", 2, TOLERANCE, None),
            ("объём", 3, VOLUME_TOLERANCE, "volume"),
            ("тариф", 2, TOLERANCE, "tariff")):
        left = postal.get(limit or "amount")
        right = ours.get(limit or "amount")
        if left is None or right is None:
            if name == "объём" and postal.get("unit") and ours.get("unit") \
                    and postal.get("unit") != ours.get("unit"):
                problems.append("объём: единицы разные")
            else:
                problems.append("%s: нет данных" % name)
            severity.append(CHECK)
            continue
        if name == "объём" and postal.get("unit") != ours.get("unit"):
            problems.append("объём: единицы разные")
            severity.append(CHECK)
            continue
        if abs(float(left) - float(right)) > tolerance:
            problems.append("%s: %s ≠ %s" % (name, _fmt(left, digits),
                                             _fmt(right, digits)))
            severity.append(DIFF)
    if DIFF in severity:
        return DIFF, "; ".join(problems)
    if CHECK in severity:
        return CHECK, "; ".join(problems)
    return MATCH, "—"


def _row_sum(rows):
    values = [row.get("amount") for row in rows if row.get("amount") is not None]
    return round(sum(float(value) for value in values), 2) if values else None


def compare(postal_rows, estimated_rows):
    """Сверка строк; возвращает статусы по услугам и итоги."""
    postal = _group(postal_rows, generated=False)
    ours = _group(estimated_rows, generated=True)
    order = {spec["key"]: index
             for index, spec in enumerate(estimate.SERVICE_SPECS)}
    component_order = {"вода": 0, "тепло": 1, "": 2}

    def key_order(key):
        service, component = key
        return (order.get(service, 99), component_order.get(component, 9), service)

    rows = []
    for key in sorted(set(postal) | set(ours), key=key_order):
        service, component = key
        left = _side(postal.get(key))
        right = _side(ours.get(key))
        status, detail = _compare_side(left, right)
        rows.append({
            "service": service,
            "component": component,
            "label": _label(service, component),
            "postal": left or {},
            "estimated": right or {},
            "status": status,
            "detail": detail,
        })

    postal_total = _row_sum(postal_rows)
    estimated_total = _row_sum(estimated_rows)
    if postal_total is None or estimated_total is None:
        total_status = CHECK
        total_difference = None
    else:
        total_difference = round(estimated_total - postal_total, 2)
        total_status = MATCH if abs(total_difference) <= TOLERANCE else DIFF
    counts = Counter(row["status"] for row in rows)
    return {
        "rows": rows,
        "postal_total": postal_total,
        "estimated_total": estimated_total,
        "total_difference": total_difference,
        "total_status": total_status,
        "counts": {
            "rows": len(rows),
            MATCH: counts.get(MATCH, 0),
            DIFF: counts.get(DIFF, 0),
            CHECK: counts.get(CHECK, 0),
        },
    }


def _volume_text(side):
    if not side or side.get("volume") is None:
        return "—"
    return "%s %s" % (_fmt(side["volume"], 3), side.get("unit") or "")


def table_rows(result):
    """Строки для st.dataframe: две квитанции на одном листе."""
    table = []
    for item in result.get("rows") or []:
        left = item.get("postal") or {}
        right = item.get("estimated") or {}
        table.append({
            "Услуга": item["label"],
            "Почтовая: объём": _volume_text(left),
            "Почтовая: тариф": _fmt(left.get("tariff")),
            "Почтовая: сумма": _fmt(left.get("amount")),
            "Расчётная: объём": _volume_text(right),
            "Расчётная: тариф": _fmt(right.get("tariff")),
            "Расчётная: сумма": _fmt(right.get("amount")),
            "Статус": item["status"],
            "Что не так": item["detail"],
        })
    return table
