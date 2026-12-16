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
