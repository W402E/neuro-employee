# -*- coding: utf-8 -*-
"""АДВОКАТ КВИТАНЦИИ — этап 7.6 «а»: разбор, классификация и таблица-образец.

Модель ничего не считает и не классифицирует. Вход — текст квитанции и результат
`receipt.parse_receipt(text)`. Классификация — словарь `data/receipt_categories.json`;
неоднозначное имя остаётся «не классифицировано». Тариф в этапе «а» не проверяется:
официального реестра тарифов в `data/` пока нет.
"""
from __future__ import annotations

import html
import json
import re
from collections import Counter
from pathlib import Path

import receipt

ROOT = Path(__file__).resolve().parent
CATEGORIES_PATH = ROOT / "data" / "receipt_categories.json"
UNKNOWN = "не классифицировано"
TARIFF_NOTE = "тариф не проверен: официального реестра тарифов в data/ пока нет"
TOLERANCE = 0.02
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
    "tariff": "Цена за единицу. Сейчас тариф не проверен: официального реестра в data/ пока нет.",
    "amount": "Начислено по строке до перерасчёта и льготы.",
    "adjustment": "Перерасчёт или льгота. В этапе «а» не заполняется: человек отметит позже.",
    "total": "Итого по строке с учётом перерасчёта и льготы. Пока равно начислено.",
    "check": "Арифметика и дубли. «нужна проверка» — сигнал человеку, а не приговор.",
    "service": "Что это значит: строка услуги в квитанции.",
}

CSS = """
.ra-wrap { margin: 6px 0 12px; }
.ra-summary { background: #f7fafc; border: 1px solid #d7e0ea; border-radius: 10px;
  padding: 10px 14px; margin-bottom: 10px; }
.ra-summary p { margin: 4px 0; }
.ra-table-wrap { overflow-x: auto; }
.ra-table { width: 100%; border-collapse: collapse; min-width: 1040px; font-size: 15px; }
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


def analyze(text, field=None, manual_rows=None, categories=None):
    """Полный разбор этапа «а»: строки, категории, дубли и арифметика."""
    value = str(text or "")
    data = categories if categories is not None else load_categories()
    field = field if field is not None else receipt.parse_receipt(value)
    rows = build_rows(value, field, data)
    for item in manual_rows or []:
        row = dict(item)
        row["category"] = row.get("category") or classify_text(row.get("name", ""), data)
        row["manual"] = True
        row["source"] = row.get("source") or "ручная строка"
        rows.append(row)

    duplicates = _mark_duplicates(rows)
    for row in rows:
        row["arithmetic"] = _row_arithmetic(row)
    total = _total_check(rows, field)
    counts = Counter(row["category"] for row in rows)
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
        "tariff": TARIFF_NOTE,
    }
    return {"rows": rows, "checks": checks, "categories": dict(counts),
            "field": field, "tariff_note": TARIFF_NOTE}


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
        '<p class="ra-warn"><b>Тариф:</b> %s.</p>' % _esc(result.get("tariff_note") or TARIFF_NOTE),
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
    ]
    body = []
    for row in rows:
        row_title = "Строка: %s. Категория: %s. Проверка: %s." % (
            row.get("name") or "", row.get("category") or "", _row_check(row))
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
        body.append(
            '<tr%s title="%s">' % (class_attr, _esc(row_title)) +
            _td(row.get("name") or "—", COLUMN_HELP["name"] + " Сейчас: " + str(row.get("name") or "")) +
            _td(row.get("category") or UNKNOWN,
                COLUMN_HELP["category"] + " Сейчас: " + str(row.get("category") or "")) +
            _td(row.get("unit") or "—", COLUMN_HELP["unit"]) +
            _td(_number(row.get("volume")), COLUMN_HELP["volume"] + " Сейчас: " + _number(row.get("volume")), "ra-num") +
            _td(_number(row.get("tariff")), COLUMN_HELP["tariff"] + " Сейчас: " + _number(row.get("tariff")), "ra-num") +
            _td(_money(row.get("amount")), COLUMN_HELP["amount"] + " Сейчас: " + _money(row.get("amount")), "ra-num") +
            _td("—", COLUMN_HELP["adjustment"]) +
            _td(_money(row.get("amount")), COLUMN_HELP["total"] + " Сейчас: " + _money(row.get("amount")), "ra-num") +
            _td_html(check_html, COLUMN_HELP["check"] + " Сейчас: " + _row_check(row)) +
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
