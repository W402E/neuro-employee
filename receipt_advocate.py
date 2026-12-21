# -*- coding: utf-8 -*-
"""АДВОКАТ КВИТАНЦИИ — этап 7.6 «а»: разбор, классификация и таблица-образец.

Модель ничего не считает и не классифицирует. Вход — текст квитанции и результат
`receipt.parse_receipt(text)`. Классификация — словарь `data/receipt_categories.json`;
неоднозначное имя остаётся «не классифицировано». Тариф сверяется с официальным
`data/tariffs/registry.json`; без записи — «тариф не проверен». «Нет основания» —
только при дословной опоре в `data/knowledge_base.json` (ЖК РФ ст. 154).
"""
from __future__ import annotations

import html
import json
import math
import re
from collections import Counter
from datetime import date
from pathlib import Path
from urllib.parse import urlparse

import receipt

ROOT = Path(__file__).resolve().parent
CATEGORIES_PATH = ROOT / "data" / "receipt_categories.json"
TARIFFS_PATH = ROOT / "data" / "tariffs" / "registry.json"
KNOWLEDGE_BASE_PATH = ROOT / "data" / "knowledge_base.json"
UNKNOWN = "не классифицировано"
TARIFF_NOTE = "тариф не проверен: официального реестра тарифов в data/ пока нет"
TARIFF_CONFIRMED = "тариф подтверждён"
TARIFF_MISMATCH = "тариф не совпал"
TARIFF_NOT_CHECKED = "тариф не проверен"
TOLERANCE = 0.02
TARIFF_TOLERANCE = 0.02
OFFICIAL_TARIFF_HOSTS = (
    "tarif.tularegion.ru",
    "publication.pravo.gov.ru",
    "pravo.gov.ru",
    "mos.ru",
    "dom.gosuslugi.ru",
    "fas.gov.ru",
)
REQUIRED_TARIFF_FIELDS = (
    "region", "service", "unit", "value", "source_url", "source_date",
    "effective_from", "checked_at",
)
BASIS_LABELS = ("есть основание", "нет основания", "нужна проверка")
BASIS_EXPECTED = {
    "часть 2, вводная часть": "включает в себя",
    "часть 2, пункт 1": "плату за содержание жилого помещения",
    "часть 2, пункт 2": "взнос на капитальный ремонт",
    "часть 2, пункт 3": "плату за коммунальные услуги",
    "часть 4": "плата за коммунальные услуги включает в себя",
}
MONTHS = {
    "январь": 1, "февраль": 2, "март": 3, "апрель": 4, "май": 5,
    "июнь": 6, "июль": 7, "август": 8, "сентябрь": 9, "октябрь": 10,
    "ноябрь": 11, "декабрь": 12,
}
CATEGORY_ORDER = (
    "коммунальные",
    "содержание жилья",
    "капремонт",
    "доп. услуги",
    "добровольные сборы",
    UNKNOWN,
)
COLUMN_HELP = {
    "name": "Название строки, как оно видно в квитанции.",
    "category": "Коммунальные, содержание жилья, капремонт, доп. услуги, добровольные сборы или не классифицировано.",
    "unit": "Единица измерения: м³, кВт·ч, Гкал. Если в строке её нет — поле пустое.",
    "volume": "Сколько ресурса или услуги в строке.",
    "tariff": "Цена за единицу. Сверяется с официальным реестром; если данных нет — «тариф не проверен».",
    "amount": "Начислено по строке до перерасчёта и льготы.",
    "adjustment": "Перерасчёт или льгота. В этапе «а» не заполняется: человек отметит позже.",
    "total": "Итого по строке с учётом перерасчёта и льготы. Пока равно начислено.",
    "check": "Арифметика и дубли. «нужна проверка» — сигнал человеку, а не приговор.",
    "basis": "Опора в базе знаний: состав платы по ЖК РФ ст. 154. «нет основания» — только если цитата есть в базе; иначе «нужна проверка».",
    "service": "Что это значит: строка услуги в квитанции.",
}

CSS = """
.ra-wrap { margin: 6px 0 12px; }
.ra-summary { background: #f7fafc; border: 1px solid #d7e0ea; border-radius: 10px;
  padding: 10px 14px; margin-bottom: 10px; }
.ra-summary p { margin: 4px 0; }
.ra-table-wrap { overflow-x: auto; }
.ra-table { width: 100%; border-collapse: collapse; min-width: 1220px; font-size: 15px; }
.ra-table th, .ra-table td { border: 1px solid #c7d2de; padding: 6px 8px; vertical-align: top; }
.ra-table th { background: #eaf1f8; text-align: left; }
.ra-table td { background: #ffffff; }
.ra-num { text-align: right; white-space: nowrap; }
.ra-dup { background: #fff4e8 !important; }
.ra-manual { background: #eef4ff !important; }
.ra-mark { display: inline-block; margin: 0 6px 0 0; padding: 1px 7px; border-radius: 9px;
  background: #dbe7f7; color: #1f3f5f; font-size: 12px; }
.ra-warn { background: #fff4e6; border-left: 4px solid #b86b00; padding: 8px 12px; }
.ra-ok { background: #eef8ef; border-left: 4px solid #2e7d32; padding: 8px 12px; }
.ra-note { color: #4b5b6b; font-size: 14px; }
.ra-badge { display: inline-block; margin-top: 3px; padding: 1px 6px; border-radius: 8px;
  font-size: 11px; line-height: 1.4; }
.ra-badge-ok { background: #e3f4e5; color: #1d5b25; }
.ra-badge-bad { background: #fde7e4; color: #8a1f11; }
.ra-badge-check { background: #fff3d6; color: #7a4b00; }
.ra-badge-none { background: #e9edf2; color: #44515f; }
"""


def default_categories_path():
    return CATEGORIES_PATH


def load_categories(path=None):
    target = Path(path) if path else default_categories_path()
    data = json.loads(target.read_text(encoding="utf-8"))
    categories = data.get("categories")
    if not isinstance(categories, list) or not categories:
        raise ValueError("словарь категорий квитанции пуст")
    return data


def default_tariffs_path():
    return TARIFFS_PATH


def _iso_date(value):
    try:
        return date.fromisoformat(str(value))
    except (TypeError, ValueError):
        return None


def _official_source(url):
    """Только официальный адрес: реестр тарифов не доверяет прочим сайтам."""
    try:
        host = (urlparse(str(url or "")).hostname or "").lower()
    except ValueError:
        return False
    return any(host == allowed or host.endswith("." + allowed)
               for allowed in OFFICIAL_TARIFF_HOSTS)


def _valid_tariff_records(items):
    if not isinstance(items, list):
        return []
    result = []
    for item in items:
        if not isinstance(item, dict):
            continue
        if any(not str(item.get(field) or "").strip() for field in REQUIRED_TARIFF_FIELDS):
            continue
        if not _official_source(item.get("source_url")):
            continue
        try:
            value = float(item.get("value"))
        except (TypeError, ValueError):
            continue
        if not math.isfinite(value) or value <= 0:
            continue
        if not _iso_date(item.get("effective_from")) or not _iso_date(item.get("checked_at")):
            continue
        record = dict(item)
        record["value"] = value
        result.append(record)
    return result


def load_tariff_registry(path=None):
    """Записи реестра тарифов; без официального адреса и даты запись не берётся."""
    target = Path(path) if path else default_tariffs_path()
    if not target.exists():
        return []
    try:
        data = json.loads(target.read_text(encoding="utf-8"))
    except Exception:      # noqa: BLE001
        return []
    items = data.get("records") if isinstance(data, dict) else data
    return _valid_tariff_records(items)


def _plain_service(value):
    text = normalize_text(value)
    return re.sub(r"[^a-zа-я0-9]+", " ", text).strip()


def _contains_phrase(text, phrase):
    return re.search(r"(?<![а-яa-z0-9])" + re.escape(phrase) + r"(?![а-яa-z0-9])", text)


def _service_key(value):
    """Единое имя услуги для строки квитанции и записи реестра."""
    text = _plain_service(value)
    if not text:
        return None
    groups = (
        ("горячая вода", ("горячая вода", "горячее водоснабжение", "гвс", "подогрев воды")),
        ("холодная вода", ("холодная вода", "холодное водоснабжение", "хвс", "питьевая вода")),
        ("водоотведение", ("водоотведение", "отведение сточных вод", "канализация")),
        ("электроэнергия", ("электроэнергия", "электроснабжение", "электричество")),
        ("отопление", ("отопление", "теплоснабжение", "тепловая энергия", "тепло")),
        ("ТКО", ("тко", "твердые коммунальные отходы",
                 "обращение с твердыми коммунальными отходами", "мусор", "вывоз мусора")),
        ("взнос на капитальный ремонт", ("взнос на капитальный ремонт", "взнос на капремонт",
                                         "капитальный ремонт", "капремонт")),
    )
    for key, phrases in groups:
        if any(_contains_phrase(text, phrase) for phrase in phrases):
            return key
    return None


def _unit_kind(value):
    """Вид величины без названия валюты: м3, кВт·ч, Гкал, кв.м."""
    text = normalize_text(value)
    text = (text.replace("³", "3").replace("²", "2").replace("·", "")
            .replace(".", "").replace(" ", ""))
    if "гкал" in text or "гдж" in text:
        return "тепло"
    if "квт" in text:
        return "электро"
    if "м3" in text or "кубм" in text:
        return "volume"
    if "квм" in text or "м2" in text:
        return "area"
    return ""


def _period_date(value):
    if isinstance(value, date):
        return value
    text = normalize_text(value)
    found = re.search(r"([а-я]+)\s+(\d{4})", text)
    if not found or found.group(1) not in MONTHS:
        return None
    return date(int(found.group(2)), MONTHS[found.group(1)], 1)


def _effective_at(record, when):
    if when is None:
        return True
    start = _iso_date(record.get("effective_from"))
    if start and when < start:
        return False
    end = _iso_date(record.get("effective_to"))
    if end and when > end:
        return False
    return True


def _tariff_source(record):
    return {
        "region": record.get("region", ""),
        "provider": record.get("provider", ""),
        "unit": record.get("unit", ""),
        "value": record.get("value"),
        "source_url": record.get("source_url", ""),
        "source_date": record.get("source_date", ""),
        "effective_from": record.get("effective_from", ""),
        "effective_to": record.get("effective_to", ""),
        "note": record.get("note", ""),
    }


def check_tariff(service, unit, tariff, records, period=None, region=None):
    """Сверить тариф строки с официальным реестром.

    Без записи об услуге (или без официального адреса) — только «не проверен».
    «Не совпал» ставится лишь тогда, когда запись с официальным источником есть.
    """
    empty = {"status": "not_checked", "label": TARIFF_NOT_CHECKED,
             "official": False, "reason": "", "source_count": 0}
    if tariff is None:
        return {**empty, "reason": "в строке нет тарифа"}
    try:
        tariff_value = float(tariff)
    except (TypeError, ValueError):
        return {**empty, "reason": "тариф не число"}
    key = _service_key(service)
    if not key:
        return {**empty, "reason": "услуга не распознана"}
    row_kind = _unit_kind(unit)
    if unit and not row_kind:
        return {**empty, "reason": "единица измерения не распознана"}
    when = _period_date(period)
    candidates = []
    for record in records:
        if _service_key(record.get("service")) != key:
            continue
        if region and normalize_text(record.get("region")) != normalize_text(region):
            continue
        record_kind = _unit_kind(record.get("unit"))
        if row_kind and record_kind != row_kind:
            continue
        if not _effective_at(record, when):
            continue
        candidates.append(record)
    if not candidates:
        reason = "в официальном реестре нет записи для услуги"
        if region:
            reason += " в регионе «%s»" % region
        return {**empty, "reason": reason}
    matches = [record for record in candidates
               if abs(float(record["value"]) - tariff_value) <= TARIFF_TOLERANCE]
    if matches:
        matched = matches[0]
        return {
            "status": "confirmed",
            "label": TARIFF_CONFIRMED,
            "official": True,
            "reason": "совпало с официальным тарифом",
            "source_count": len(candidates),
            "matched": _tariff_source(matched),
            "sources": [_tariff_source(record) for record in matches],
        }
    sources = []
    seen = set()
    for record in candidates:
        source = _tariff_source(record)
        marker = (source["source_url"], source["source_date"], source["region"])
        if marker in seen:
            continue
        seen.add(marker)
        sources.append(source)
    return {
        "status": "mismatch",
        "label": TARIFF_MISMATCH,
        "official": True,
        "reason": "ни одно официальное значение не совпало",
        "source_count": len(candidates),
        "official_values": sorted({float(record["value"]) for record in candidates}),
        "sources": sources,
    }


def load_base_records(path=None):
    target = Path(path) if path else KNOWLEDGE_BASE_PATH
    if not target.exists():
        return []
    try:
        data = json.loads(target.read_text(encoding="utf-8"))
    except Exception:      # noqa: BLE001
        return []
    records = data.get("records") if isinstance(data, dict) else data
    return records if isinstance(records, list) else []


def _basis_available(records):
    """Какие пункты ЖК РФ ст. 154 есть в базе — дословно и с нужной фразой."""
    found = {}
    for record in records:
        if not isinstance(record, dict):
            continue
        document = normalize_text(record.get("document"))
        if not document.startswith("жк рф от 29.12.2004"):
            continue
        clause = normalize_text(record.get("clause"))
        expected = BASIS_EXPECTED.get(clause)
        if expected and expected in normalize_text(record.get("text")):
            found[clause] = record
    return found


def check_basis(category, records):
    """Опора строки в базе знаний. Нет опоры — только «нужна проверка»."""
    available = _basis_available(records)
    category = str(category or UNKNOWN)
    if category == "коммунальные":
        if "часть 4" in available:
            return {"status": "ok", "label": "есть основание",
                    "clause": "ЖК РФ ст. 154, ч. 4",
                    "reason": "коммунальные услуги прямо названы в составе платы"}
        return {"status": "check", "label": "нужна проверка",
                "reason": "нет в базе цитаты ЖК РФ ст. 154, ч. 4"}
    if category == "содержание жилья":
        if "часть 2, пункт 1" in available:
            return {"status": "ok", "label": "есть основание",
                    "clause": "ЖК РФ ст. 154, ч. 2, п. 1",
                    "reason": "содержание жилого помещения названо в составе платы"}
        return {"status": "check", "label": "нужна проверка",
                "reason": "нет в базе цитаты ЖК РФ ст. 154, ч. 2, п. 1"}
    if category == "капремонт":
        if "часть 2, пункт 2" in available:
            return {"status": "ok", "label": "есть основание",
                    "clause": "ЖК РФ ст. 154, ч. 2, п. 2",
                    "reason": "взнос на капитальный ремонт назван в составе платы"}
        return {"status": "check", "label": "нужна проверка",
                "reason": "нет в базе цитаты ЖК РФ ст. 154, ч. 2, п. 2"}
    if category == "добровольные сборы":
        required = ("часть 2, вводная часть", "часть 2, пункт 1",
                    "часть 2, пункт 2", "часть 2, пункт 3", "часть 4")
        if all(clause in available for clause in required):
            return {"status": "no_basis", "label": "нет основания",
                    "clause": "ЖК РФ ст. 154, ч. 2 и ч. 4",
                    "reason": "в составе платы такого обязательного платежа нет"}
        return {"status": "check", "label": "нужна проверка",
                "reason": "в базе нет полной цитаты о составе платы"}
    if category == "доп. услуги":
        return {"status": "check", "label": "нужна проверка",
                "reason": "в ст. 154 не входит в обязательную плату; возможна по договору"}
    return {"status": "check", "label": "нужна проверка",
            "reason": "категория не даёт однозначной опоры в базе"}


def normalize_text(text):
    value = str(text or "").casefold().replace("ё", "е")
    return re.sub(r"\s+", " ", value).strip()


def _alias_matches(line, categories):
    normalized = normalize_text(line)
    matches = []
    for category in categories:
        label = str(category.get("label") or UNKNOWN)
        for alias in category.get("aliases") or []:
            needle = normalize_text(alias)
            if not needle:
                continue
            pattern = r"(?<![а-яa-z0-9])" + re.escape(needle) + r"(?![а-яa-z0-9])"
            for found in re.finditer(pattern, normalized):
                matches.append((found.start(), found.end(),
                                found.end() - found.start(), label))
    kept = []
    for match in matches:
        inside = any(other[2] > match[2] and other[0] <= match[0]
                     and other[1] >= match[1] for other in matches)
        if not inside:
            kept.append(match)
    return kept


def classify_text(text, categories=None):
    """Вернуть категорию строки; два разных смысла в одной строке — не классифицировано."""
    data = categories if categories is not None else load_categories()
    kept = _alias_matches(text, data.get("categories") or [])
    labels = {item[3] for item in kept}
    if len(labels) == 1:
        return labels.pop()
    return str(data.get("unknown_label") or UNKNOWN)


def name_from_line(line):
    """Название услуги из строки: текст до первого числа, без нумерации списка."""
    value = re.sub(r"^\s*\d+[.)]\s*", "", str(line or ""))
    value = re.split(r"\d", value, maxsplit=1)[0]
    value = re.sub(r"\s+", " ", value).strip(" ,.;:—–-")
    return value[:120]


def detect_unit(line):
    normalized = receipt._normalize(str(line or ""))
    for unit in sorted(receipt.UNITS, key=len, reverse=True):
        if unit in normalized:
            return unit
    return ""


def _line_numbers(line):
    return [value for _start, _end, value, _text in receipt._all_numbers(line) if value > 0]


def build_rows(text, field=None, categories=None):
    """Строки квитанции: услуги с единицами и строки без единиц (содержание, капремонт)."""
    data = categories if categories is not None else load_categories()
    normalized = receipt._normalize(str(text or ""))
    field = field if field is not None else receipt.parse_receipt(normalized)
    by_line = {}
    for service in field.get("services") or []:
        by_line[normalize_text(service.get("line"))] = service

    rows = []
    for line in normalized.splitlines():
        raw = line.strip()
        if not raw:
            continue
        service = by_line.get(normalize_text(raw[:120]))
        unit = detect_unit(raw)
        category = classify_text(raw, data)
        if service is None and not unit and category == UNKNOWN:
            continue
        values = _line_numbers(raw)
        if service is not None:
            amount = service.get("amount")
            volume = service.get("volume")
            tariff = service.get("tariff")
            unit = service.get("unit") or unit
        else:
            if not values:
                continue
            amount = max(values)
            volume = None
            tariff = None
        if amount is None:
            continue
        name = name_from_line(raw) or category
        rows.append({
            "name": name,
            "unit": unit or "",
            "volume": volume,
            "tariff": tariff,
            "amount": round(float(amount), 2),
            "category": category,
            "line": raw[:240],
            "manual": False,
            "source": "документ",
        })
    return rows


def manual_row(name, amount, note="", categories=None):
    """Ручная строка этапа «а»: человек сам вписал дописку, она помечена."""
    text = str(name or "").strip()
    if not text:
        raise ValueError("нужно название рукописной строки")
    try:
        value = round(float(amount), 2)
    except (TypeError, ValueError) as problem:
        raise ValueError("нужна сумма рукописной строки") from problem
    if value <= 0:
        raise ValueError("сумма рукописной строки должна быть больше нуля")
    return {
        "name": text,
        "unit": "",
        "volume": None,
        "tariff": None,
        "amount": value,
        "category": classify_text(text, categories),
        "line": text[:240],
        "manual": True,
        "source": "ручная строка",
        "note": str(note or "").strip(),
    }


def _duplicate_key(row):
    def rounded(value):
        return None if value is None else round(float(value), 2)

    return (normalize_text(row.get("name")), row.get("unit") or "",
            rounded(row.get("volume")), rounded(row.get("tariff")),
            rounded(row.get("amount")))


def _mark_duplicates(rows):
    seen = {}
    count = 0
    for row in rows:
        key = _duplicate_key(row)
        if key in seen:
            row["duplicate"] = True
            count += 1
        else:
            row["duplicate"] = False
            seen[key] = True
    return count


def _row_arithmetic(row):
    volume = row.get("volume")
    tariff = row.get("tariff")
    amount = row.get("amount")
    if volume is None or tariff is None or amount is None:
        return {"status": "not_checked", "label": "не проверено", "difference": None}
    expected = round(float(volume) * float(tariff), 2)
    difference = round(abs(expected - float(amount)), 2)
    confirmed = difference <= TOLERANCE
    return {
        "status": "ok" if confirmed else "check",
        "label": "сходится" if confirmed else "нужна проверка",
        "expected": expected,
        "difference": difference,
    }


def _total_check(rows, field):
    total = field.get("payable_total")
    if total is None:
        total = field.get("charged_total")
    amounts = [row["amount"] for row in rows if row.get("amount") is not None]
    services_total = round(sum(amounts), 2) if amounts else None
    if total is None or services_total is None:
        return {
            "status": "not_checked", "label": "не проверено",
            "services_total": services_total, "document_total": total,
            "difference": None,
        }
    total = round(float(total), 2)
    difference = round(abs(services_total - total), 2)
    confirmed = difference <= TOLERANCE
    return {
        "status": "ok" if confirmed else "check",
        "label": "сумма строк = итог" if confirmed else "нужна проверка",
        "services_total": services_total, "document_total": total,
        "difference": difference,
    }


def _tariff_note(rows, records):
    if not records:
        return TARIFF_NOTE
    labels = Counter(row["tariff_check"]["label"] for row in rows)
    return ("Официальный реестр: записей %d. Тариф подтверждён — %d; не совпал — %d; "
            "не проверен — %d." % (
                len(records), labels.get(TARIFF_CONFIRMED, 0),
                labels.get(TARIFF_MISMATCH, 0), labels.get(TARIFF_NOT_CHECKED, 0)))


def _basis_note(rows):
    labels = Counter(row["basis"]["label"] for row in rows)
    return ("Опора в базе: есть основание — %d; нет основания — %d; нужна проверка — %d."
            % (labels.get("есть основание", 0), labels.get("нет основания", 0),
               labels.get("нужна проверка", 0)))


def analyze(text, field=None, manual_rows=None, categories=None,
            tariffs=None, base_records=None, region=None):
    """Полный разбор: строки, категории, дубли, арифметика, тариф и основание."""
    value = str(text or "")
    data = categories if categories is not None else load_categories()
    field = field if field is not None else receipt.parse_receipt(value)
    if tariffs is None:
        tariff_records = load_tariff_registry()
    elif isinstance(tariffs, (str, Path)):
        tariff_records = load_tariff_registry(tariffs)
    else:
        tariff_records = _valid_tariff_records(list(tariffs))
    if base_records is None:
        knowledge_records = load_base_records()
    elif isinstance(base_records, (str, Path)):
        knowledge_records = load_base_records(base_records)
    else:
        knowledge_records = list(base_records)
    rows = build_rows(value, field, data)
    for item in manual_rows or []:
        row = dict(item)
        row["category"] = row.get("category") or classify_text(row.get("name", ""), data)
        row["manual"] = True
        row["source"] = row.get("source") or "ручная строка"
        rows.append(row)

    period = field.get("period")
    for row in rows:
        row["tariff_check"] = check_tariff(
            row.get("name"), row.get("unit"), row.get("tariff"),
            tariff_records, period=period, region=region)
        row["basis"] = check_basis(row.get("category"), knowledge_records)
    duplicates = _mark_duplicates(rows)
    for row in rows:
        row["arithmetic"] = _row_arithmetic(row)
    total = _total_check(rows, field)
    counts = Counter(row["category"] for row in rows)
    tariff_labels = Counter(row["tariff_check"]["label"] for row in rows)
    basis_labels = Counter(row["basis"]["label"] for row in rows)
    tariff_note = _tariff_note(rows, tariff_records)
    basis_note = _basis_note(rows)
    checks = {
        "rows": len(rows),
        "classified": sum(1 for row in rows if row["category"] != UNKNOWN),
        "unknown": sum(1 for row in rows if row["category"] == UNKNOWN),
        "duplicates": duplicates,
        "manual": sum(1 for row in rows if row.get("manual")),
        "arithmetic_ok": sum(1 for row in rows
                             if row["arithmetic"]["status"] == "ok"),
        "arithmetic_check": sum(1 for row in rows
                                if row["arithmetic"]["status"] == "check"),
        "arithmetic_not_checked": sum(1 for row in rows
                                      if row["arithmetic"]["status"] == "not_checked"),
        "total": total,
        "tariff": tariff_note,
        "tariff_records": len(tariff_records),
        "tariff_confirmed": tariff_labels.get(TARIFF_CONFIRMED, 0),
        "tariff_mismatch": tariff_labels.get(TARIFF_MISMATCH, 0),
        "tariff_not_checked": tariff_labels.get(TARIFF_NOT_CHECKED, 0),
        "basis": basis_note,
        "basis_available": bool(_basis_available(knowledge_records)),
        "basis_ok": basis_labels.get("есть основание", 0),
        "no_basis": basis_labels.get("нет основания", 0),
        "basis_check": basis_labels.get("нужна проверка", 0),
    }
    return {"rows": rows, "checks": checks, "categories": dict(counts),
            "field": field, "tariff_note": tariff_note, "basis_note": basis_note}


def _money(value):
    if value is None:
        return "—"
    return ("%.2f" % float(value)).replace(".", ",")


def _number(value):
    if value is None:
        return "—"
    return ("%.2f" % float(value)).replace(".", ",")


def _esc(value):
    return html.escape(str(value), quote=True)


def _th(text, help_text):
    return '<th title="%s">%s</th>' % (_esc(help_text), _esc(text))


def _td(text, help_text="", css=""):
    attrs = ' class="%s"' % css if css else ""
    if help_text:
        attrs += ' title="%s"' % _esc(help_text)
    return "<td%s>%s</td>" % (attrs, _esc(text))


def _td_html(markup, help_text="", css=""):
    attrs = ' class="%s"' % css if css else ""
    if help_text:
        attrs += ' title="%s"' % _esc(help_text)
    return "<td%s>%s</td>" % (attrs, markup)


def _badge(label, kind):
    css = {
        "ok": "ra-badge-ok", "bad": "ra-badge-bad",
        "check": "ra-badge-check", "none": "ra-badge-none",
    }.get(kind, "ra-badge-none")
    return '<span class="ra-badge %s">%s</span>' % (css, _esc(label))


def _tariff_badge_kind(status):
    if status == "confirmed":
        return "ok"
    if status == "mismatch":
        return "bad"
    return "none"


def _tariff_tooltip(row):
    info = row.get("tariff_check") or {}
    parts = [str(info.get("label") or TARIFF_NOT_CHECKED)]
    if info.get("reason"):
        parts.append(str(info.get("reason")))
    if info.get("status") == "confirmed":
        matched = info.get("matched") or {}
        parts.append("Официально: %s %s; %s; %s" % (
            matched.get("unit") or "", _number(matched.get("value")),
            matched.get("provider") or matched.get("region") or "",
            matched.get("source_url") or ""))
    elif info.get("status") == "mismatch":
        values = info.get("official_values") or []
        shown = ", ".join(_number(item) for item in values[:5])
        if len(values) > 5:
            shown += " и ещё %d" % (len(values) - 5)
        parts.append("Официальные значения: %s" % (shown or "—"))
        sources = info.get("sources") or []
        if sources:
            source = sources[0]
            parts.append("Источник: %s; %s" % (
                source.get("provider") or source.get("region") or "",
                source.get("source_url") or ""))
    return ". ".join(piece for piece in parts if piece)


def _basis_tooltip(row):
    info = row.get("basis") or {}
    parts = [str(info.get("label") or "нужна проверка")]
    if info.get("clause"):
        parts.append(str(info["clause"]))
    if info.get("reason"):
        parts.append(str(info["reason"]))
    return ". ".join(parts)


def _row_check(row):
    label = row["arithmetic"]["label"]
    marks = []
    if row.get("duplicate"):
        marks.append("дубль")
    if row.get("manual"):
        marks.append("ручная строка")
    return " / ".join(marks + [label])


def _category_line(categories):
    parts = []
    for label in CATEGORY_ORDER:
        count = categories.get(label, 0)
        if count:
            parts.append("%s — %d" % (label, count))
    return "; ".join(parts) if parts else "—"


def render_html(result):
    """HTML-таблица для st.markdown(..., unsafe_allow_html=True)."""
    rows = result.get("rows") or []
    checks = result.get("checks") or {}
    field = result.get("field") or {}
    if not rows:
        return '<div class="ra-wrap"><p>Строки квитанции не найдены. ' \
               'Проверьте, что в разделе «Документ» выбрана квитанция.</p></div>'
    total = checks.get("total") or {}
    total_class = "ra-ok" if total.get("status") == "ok" else "ra-warn"
    tariff_class = "ra-ok" if not (checks.get("tariff_mismatch") or
                                   checks.get("tariff_not_checked")) else "ra-warn"
    basis_class = "ra-ok" if not (checks.get("no_basis") or
                                  checks.get("basis_check")) else "ra-warn"
    summary = [
        '<div class="ra-summary">',
        '<p><b>Период:</b> %s. <b>Итог к оплате:</b> %s ₽. '
        '<b>Сумма строк:</b> %s ₽.</p>' % (
            _esc(field.get("period") or "не распознан"),
            _esc(_money(total.get("document_total"))),
            _esc(_money(total.get("services_total")))),
        '<p class="%s"><b>Сумма строк = итог:</b> %s (разница %s ₽).</p>' % (
            total_class, _esc(total.get("label") or "не проверено"),
            _esc(_money(total.get("difference")))),
        '<p><b>Дубли:</b> %d. <b>Ручных строк:</b> %d. '
        '<b>Классифицировано:</b> %d из %d.</p>' % (
            checks.get("duplicates", 0), checks.get("manual", 0),
            checks.get("classified", 0), checks.get("rows", 0)),
        '<p><b>Категории:</b> %s.</p>' % _esc(_category_line(result.get("categories") or {})),
        '<p class="%s"><b>Тариф:</b> %s</p>' % (
            tariff_class, _esc(result.get("tariff_note") or TARIFF_NOTE)),
        '<p class="%s"><b>Основание:</b> %s</p>' % (
            basis_class, _esc(result.get("basis_note") or "нужна проверка")),
        '</div>',
    ]

    headers = [
        _th("Услуга", COLUMN_HELP["name"]),
        _th("Категория", COLUMN_HELP["category"]),
        _th("Ед. изм.", COLUMN_HELP["unit"]),
        _th("Объём", COLUMN_HELP["volume"]),
        _th("Тариф, ₽", COLUMN_HELP["tariff"]),
        _th("Начислено, ₽", COLUMN_HELP["amount"]),
        _th("Перерасчёт/льгота", COLUMN_HELP["adjustment"]),
        _th("Итого, ₽", COLUMN_HELP["total"]),
        _th("Проверка", COLUMN_HELP["check"]),
        _th("Основание", COLUMN_HELP["basis"]),
    ]
    body = []
    for row in rows:
        tariff_info = row.get("tariff_check") or {}
        basis_info = row.get("basis") or {}
        row_title = ("Строка: %s. Категория: %s. Проверка: %s. Тариф: %s. Основание: %s." % (
            row.get("name") or "", row.get("category") or "", _row_check(row),
            _tariff_tooltip(row), _basis_tooltip(row)))
        classes = []
        if row.get("duplicate"):
            classes.append("ra-dup")
        if row.get("manual"):
            classes.append("ra-manual")
        class_attr = ' class="%s"' % " ".join(classes) if classes else ""
        check_html = _row_check(row)
        if row.get("manual"):
            check_html = '<span class="ra-mark">ручная строка</span>' + _esc(
                row["arithmetic"]["label"])
        tariff_html = _esc(_number(row.get("tariff"))) + "<br>" + _badge(
            tariff_info.get("label") or TARIFF_NOT_CHECKED,
            _tariff_badge_kind(tariff_info.get("status")))
        basis_kind = {"есть основание": "ok", "нет основания": "bad",
                      "нужна проверка": "check"}.get(
                          basis_info.get("label"), "check")
        basis_html = _badge(basis_info.get("label") or "нужна проверка", basis_kind)
        body.append(
            '<tr%s title="%s">' % (class_attr, _esc(row_title)) +
            _td(row.get("name") or "—", COLUMN_HELP["name"] + " Сейчас: " + str(row.get("name") or "")) +
            _td(row.get("category") or UNKNOWN,
                COLUMN_HELP["category"] + " Сейчас: " + str(row.get("category") or "")) +
            _td(row.get("unit") or "—", COLUMN_HELP["unit"]) +
            _td(_number(row.get("volume")), COLUMN_HELP["volume"] + " Сейчас: " + _number(row.get("volume")), "ra-num") +
            _td_html(tariff_html, COLUMN_HELP["tariff"] + " " + _tariff_tooltip(row), "ra-num") +
            _td(_money(row.get("amount")), COLUMN_HELP["amount"] + " Сейчас: " + _money(row.get("amount")), "ra-num") +
            _td("—", COLUMN_HELP["adjustment"]) +
            _td(_money(row.get("amount")), COLUMN_HELP["total"] + " Сейчас: " + _money(row.get("amount")), "ra-num") +
            _td_html(check_html, COLUMN_HELP["check"] + " Сейчас: " + _row_check(row)) +
            _td_html(basis_html, _basis_tooltip(row)) +
            "</tr>"
        )
    return "".join([
        '<div class="ra-wrap">',
        "<style>", CSS, "</style>",
        "".join(summary),
        '<div class="ra-table-wrap"><table class="ra-table"><thead><tr>',
        "".join(headers),
        "</tr></thead><tbody>",
        "".join(body),
        "</tbody></table></div>",
        "</div>",
    ])
