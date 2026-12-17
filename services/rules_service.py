# -*- coding: utf-8 -*-
"""Правила: коды, вид документа и поиск по нормативной базе."""
import codes
import core


def check_codes(text):
    """Сверка кодов в тексте: список проверок (без обращения к сети)."""
    return codes.check_text(text or "")


def search_laws(question, records=None, engine=None):
    """Поиск по базе знаний. Движок можно не указывать — работает без Ollama."""
    if records is None:
        records = core.load_base()
    if engine is None:
        return core.search_base(question, records)
    return core.search_base(question, records, engine=engine)


def document_type(text):
    """Вид документа по правилам."""
    return core.document_type(text or "")


def additional_total(rows):
    """Сумма дополнительных услуг; строки без наименования не считаются."""
    total = 0.0
    for row in rows or []:
        name = str(row.get("Наименование", "")).strip()
        if not name:
            continue
        try:
            total += float(str(row.get("Сумма, ₽", 0) or 0).replace(",", "."))
        except (TypeError, ValueError):
            continue
    return round(total, 2)
