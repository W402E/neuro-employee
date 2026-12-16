# -*- coding: utf-8 -*-
"""Документ: разбор текста, поля, карточка, значимость и трассировка."""
import core
import doc_fields
import glossary
from services import rules_service
from models import CodeCheck, DocumentField

# Поля, которые ведёт doc_fields: у старого разбора они убираются и заменяются.
DOC_OVERLAY_KEYS = ("инн", "кпп", "счёт", "счет", "получател", "адрес", "дата",
                    "сумма", "к оплате", "итого", "период", "код (")
DOC_OVERLAY_NAMES = {"inn": "ИНН", "kpp": "КПП", "account": "расчётный счёт",
                     "recipient": "получатель", "address": "адрес",
                     "total": "итого к оплате", "period": "расчётный период"}
RECEIPT_WORDS = ("квитанц", "платёж", "платеж")


def analyse_text(pages, name):
    """Разбор готового текста: вид, поля, коды, карточка, значимость."""
    full_text = "\n".join(page["text"] for page in pages)
    doc_type = rules_service.document_type(full_text)
    fields = core.extract_fields(pages, doc_type)
    if len(fields) < 6:          # догадки — только когда правилами нашлось мало
        fields += core.guess_fields(pages, fields, limit=6)
    fields = core.mark_values(fields)
    card = core.document_card(doc_type, fields, [])
    blank = core.empty_form(full_text, fields)
    checks = rules_service.check_codes(full_text)
    abbreviations = glossary.find_in_text(full_text)
    return {"pages": pages, "text": full_text, "type": doc_type, "fields": fields,
            "card": card, "blank": blank, "checks": checks,
            "abbreviations": abbreviations, "name": name, "codes": []}


def qr_text(found):
    """Текст QR-кода: он главнее бумажного текста (правило 4 в doc_fields)."""
    for item in found or []:
        if "QR" in str(item.get("format", "")).upper():
            return item.get("text", "")
    return ""


def _money(value):
    """2494.71 → «2 494,71» — так сумма читается человеком."""
    return "{:,.2f}".format(float(value)).replace(",", " ").replace(".", ",")


def doc_fields_overlay(fields, text, qr_text="", doc_type=""):
    """Поля акта по новым правилам (08.12.2026).

    Старый core.extract_fields не меняется. Его поля остаются, кроме тех, которые
    ведёт doc_fields (коды, суммы, получатель, адрес, даты): их место занимает
    новая логика — без служебных блоков, без «получателя-периода» и без обрезков.
    Значение None в акт не попадает вовсе.
    """
    kept = []
    for item in fields or []:
        name = str(item.get("field", "")).lower()
        if any(key in name for key in DOC_OVERLAY_KEYS):
            continue
        kept.append(item)
    fresh = doc_fields.extract_fields(text or "", qr_text or "")
    receipt = any(word in str(doc_type or "").lower() for word in RECEIPT_WORDS)
    for key, title in DOC_OVERLAY_NAMES.items():
        entry = fresh.get(key) or {}
        value = entry.get("value")
        if value is None:
            continue
        if key == "total":
            value = _money(value)
        if key == "recipient":
            value = str(value)
            if value.count('"') >= 2:
                value = value.replace('"', "«", 1).replace('"', "»", 1)
        if key == "period":
            text_value = str(value)
            looks_like_date = (len(text_value) == 10 and text_value[2] == "."
                               and text_value[5] == ".")
            if looks_like_date or not receipt:
                title = "дата документа"
        kept.append({"field": title, "value": str(value), "page": 1, "line": 0,
                     "how": "из QR-кода" if entry.get("source") == "QR"
                            else "правило doc_fields: без служебных блоков"})
    return core.mark_values(kept)


def trace_rows(fields, checks=(), pages=None):
    """Трассировка: что найдено, где (страница и фрагмент), правилом и с итогом."""
    page_lines = {}
    for page in pages or []:
        page_lines[page.get("page")] = (page.get("text") or "").splitlines()
    rows = []
    for item in fields or []:
        model = DocumentField(
            name=str(item.get("field", "")),
            value=str(item.get("value", "")),
            page=item.get("page"), line=item.get("line"),
            kind=str(item.get("kind", "")), how=str(item.get("how", "")),
            label=str(item.get("label", "")),
        )
        fragment = ""
        lines = page_lines.get(model.page) or []
        if model.line and 1 <= model.line <= len(lines):
            fragment = lines[model.line - 1].strip()[:160]
        rows.append({"Поле": model.name, "Значение": model.value,
                     "Место": "стр. %s, строка %s" % (model.page, model.line),
                     "Фрагмент": fragment,
                     "Правило": model.how, "Итог": "найдено"})
    for item in checks or []:
        verdict = str(item.get("verdict", ""))
        model = CodeCheck(
            code=str(item.get("code", "")), value=str(item.get("value", "")),
            verdict=verdict, valid=("не сходится" not in verdict.lower()
                                    and "не верн" not in verdict.lower()),
            how="арифметика" if item.get("reliable") else "формат",
            meaning=str(item.get("meaning", "")),
        )
        rows.append({"Поле": "код " + model.code, "Значение": model.value,
                     "Место": "текст документа", "Правило": model.how, "Итог": model.verdict})
    return rows
