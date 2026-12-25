# -*- coding: utf-8 -*-
"""КВИТАНЦИЯ ПО АДРЕСУ — этап 7.15: расчёт «как должно быть» по тарифам.

Код берёт тариф из официального реестра `data/tariffs/registry.json` и
считает строки по простым формулам ПП 354: объём × тариф, норматив × жители
(или площадь) × тариф, площадь × тариф. Нормативы в реестре не хранятся —
их вводит человек; выдуманных норм здесь нет. Поставщик/вариант тарифа
выбирается человеком: привязки «адрес → котельная» в реестре нет.
"""
from __future__ import annotations

from datetime import date
from pathlib import Path

import receipt_advocate as ra

ROOT = Path(__file__).resolve().parent
TARIFFS_PATH = ROOT / "data" / "tariffs" / "registry.json"

CITY_REGIONS = {
    "Тула": ("Тула", "Тульская область"),
    "Москва": ("Москва",),
}
MONTHS = (
    "Январь", "Февраль", "Март", "Апрель", "Май", "Июнь",
    "Июль", "Август", "Сентябрь", "Октябрь", "Ноябрь", "Декабрь",
)
SERVICE_SPECS = (
    {"key": "холодная вода", "label": "Холодная вода", "unit": "м³",
     "kind": "meter_norm", "norm_per": "residents"},
    {"key": "горячая вода", "label": "Горячая вода", "unit": "м³ + Гкал",
     "kind": "hot", "norm_per": "residents"},
    {"key": "водоотведение", "label": "Водоотведение", "unit": "м³",
     "kind": "meter_norm", "norm_per": "residents"},
    {"key": "электроэнергия", "label": "Электроэнергия", "unit": "кВт·ч",
     "kind": "meter_norm", "norm_per": "residents"},
    {"key": "отопление", "label": "Отопление", "unit": "Гкал",
     "kind": "meter_norm", "norm_per": "area"},
    {"key": "ТКО", "label": "ТКО", "unit": "м³",
     "kind": "meter_norm", "norm_per": "residents"},
    {"key": "взнос на капитальный ремонт",
     "label": "Взнос на капитальный ремонт", "unit": "кв.м",
     "kind": "area", "norm_per": None},
)
SPECS = {item["key"]: item for item in SERVICE_SPECS}


def load_records():
    """Официальные записи тарифов; проверку источников делает receipt_advocate."""
    return ra.load_tariff_registry(TARIFFS_PATH)


def period_options(year=2026):
    """Варианты периода для экрана: (подпись, первое число месяца)."""
    return [(f"{name} {year}", date(year, number, 1))
            for number, name in enumerate(MONTHS, 1)]


def period_date(value):
    """Дата периода: date или строка «Ноябрь 2026» → первое число месяца."""
    if isinstance(value, date):
        return value.replace(day=1)
    found = ra._period_date(value)
    if found is None:
        raise ValueError("период должен быть датой или «Месяц Год»")
    return found


def period_label(value):
    if isinstance(value, date):
        return f"{MONTHS[value.month - 1]} {value.year}"
    return str(value or "")


def _effective(record, when):
    try:
        start = date.fromisoformat(str(record.get("effective_from")))
    except (TypeError, ValueError):
        return False
    raw_end = record.get("effective_to")
    if not raw_end:
        return start <= when
    try:
        end = date.fromisoformat(str(raw_end))
    except (TypeError, ValueError):
        return False
    return start <= when and when <= end


def _group_key(service, record):
    provider = str(record.get("provider") or "").strip()
    note = str(record.get("note") or "").strip()
    if service == "горячая вода":
        return provider or note or str(record.get("region") or "")
    parts = [provider] if provider else []
    if note:
        parts.append(note)
    return " · ".join(parts) or str(record.get("region") or "")


def _component(service, record):
    if service != "горячая вода":
        return ""
    value = str(record.get("component") or "").strip().lower()
    if value in ("вода", "тепло"):
        return value
    kind = ra._unit_kind(record.get("unit"))
    if kind == "volume":
        return "вода"
    if kind == "тепло":
        return "тепло"
    return ""


def _unit(record):
    value = str(record.get("unit") or "").replace("руб./", "").replace(" в месяц", "")
    return value.strip()


def _money(value):
    if value is None:
        return "—"
    return ("%.2f" % float(value)).replace(".", ",")


def _group_label(service, records):
    provider = str(records[0].get("provider") or "").strip()
    note = str(records[0].get("note") or "").strip()
    if service == "горячая вода":
        parts = []
        by_component = {}
        for record in records:
            by_component.setdefault(_component(service, record), record)
        for component in ("вода", "тепло"):
            record = by_component.get(component)
            if record is None:
                continue
            parts.append("%s: %s %s" % (component, _money(record.get("value")),
                                       _unit(record)))
        label = provider or note or "—"
        if parts:
            label += " · " + "; ".join(parts)
        return label
    record = records[0]
    parts = [provider] if provider else []
    if note:
        parts.append(note)
    parts.append("%s %s" % (_money(record.get("value")), _unit(record)))
    return " · ".join(parts)


def tariff_groups(records, city, service, period):
    """Варианты тарифа для города и услуги; группировка — по поставщику/варианту."""
    if city not in CITY_REGIONS or service not in SPECS:
        return []
    when = period_date(period)
    regions = CITY_REGIONS[city]
    buckets = {}
    for record in records:
        if ra._service_key(record.get("service")) != service:
            continue
        if str(record.get("region") or "") not in regions:
            continue
        if not _effective(record, when):
            continue
        buckets.setdefault(_group_key(service, record), []).append(record)
    groups = []
    for item in buckets.values():
        components = {}
        for record in item:
            component = _component(service, record)
            components.setdefault(component, record)
        groups.append({
            "service": service,
            "provider": str(item[0].get("provider") or "").strip(),
            "note": str(item[0].get("note") or "").strip(),
            "records": item,
            "components": components,
            "label": _group_label(service, item),
        })
    groups.sort(key=lambda group: group["label"])
    return groups


def _mode_label(mode):
    return {"meter": "счётчик", "norm": "норматив", "area": "площадь"}.get(
        mode, mode or "—")


def _quantity(spec, mode, component, values, area, residents):
    area_value = float(area or 0.0)
    residents_value = float(residents or 0.0)
    if spec["kind"] == "area":
        return area_value
    value = float(values.get(component) or 0.0)
    if mode == "meter":
        return value
    if mode == "norm":
        base = area_value if spec["norm_per"] == "area" else residents_value
        return value * base
    raise ValueError("режим должен быть meter, norm или area")


def calculate_receipt(city, period, area, residents, selections,
                      records=None, address=""):
    """Собрать строки квитанции «как должно быть» из выбранных тарифов.

    `selections` — список словарей:
    {"service": ключ, "group": группа из tariff_groups, "mode": meter/norm/area,
     "values": {"вода": 3.5, "тепло": 0.2}}.
    Для обычной услуги ключ компонента — пустая строка.
    """
    if city not in CITY_REGIONS:
        raise ValueError("город должен быть Тула или Москва")
    when = period_date(period)
    rows = []
    for selection in selections or []:
        service = selection.get("service")
        spec = SPECS.get(service)
        group = selection.get("group")
        if spec is None or not group:
            continue
        mode = selection.get("mode") or ("area" if spec["kind"] == "area" else "meter")
        values = selection.get("values") or {}
        for component, record in (group.get("components") or {}).items():
            quantity = _quantity(spec, mode, component, values, area, residents)
            tariff = float(record.get("value") or 0.0)
            name = spec["label"]
            if component:
                name += " — " + component
            rows.append({
                "service": service,
                "component": component,
                "name": name,
                "unit": _unit(record),
                "mode": _mode_label(mode),
                "volume": round(max(0.0, quantity), 3),
                "tariff": round(tariff, 4),
                "amount": round(max(0.0, quantity) * tariff, 2),
                "provider": group.get("provider") or "",
                "source_url": record.get("source_url") or "",
                "source_date": record.get("source_date") or "",
                "effective_from": record.get("effective_from") or "",
                "effective_to": record.get("effective_to") or "",
            })
    total = round(sum(row["amount"] for row in rows), 2)
    return {
        "city": city,
        "address": str(address or "").strip(),
        "period": period_label(when),
        "area": round(float(area or 0.0), 2),
        "residents": int(residents or 0),
        "rows": rows,
        "total": total,
    }


def row_columns(row):
    """Строка для экрана: подписи и числа без потери единицы измерения."""
    return {
        "Услуга": row.get("name") or "",
        "Поставщик": row.get("provider") or "—",
        "Режим": row.get("mode") or "—",
        "Объём": row.get("volume"),
        "Ед.": row.get("unit") or "",
        "Тариф, ₽": row.get("tariff"),
        "Сумма, ₽": row.get("amount"),
    }
