# -*- coding: utf-8 -*-
"""Аудит 07.12.2026, пункт 3 (продолжение): ключи манифеста — латиницей.

Меняет в коде только строковые ключи данных и путь к манифесту; русский текст,
который видит человек, не трогает.
"""
import io

SCHEMA_PAIRS = [
    ('"data", "схема.json"', '"data", "schema.json"'),
    ("data/схема.json", "data/schema.json"),
    ('{"имя_набора": "", "сектор": "", "версия_набора": 0, "ядро": {}, '
     '"ошибка": "нет файла"}',
     '{"pack_name": "", "sector": "", "pack_version": 0, "core": {}, '
     '"error": "нет файла"}'),
    ('"имя_набора"', '"pack_name"'),
    ('"сектор"', '"sector"'),
    ('"версия_набора"', '"pack_version"'),
    ('"ядро_версия"', '"core_version"'),
    ('pack_data.get("ядро")', 'pack_data.get("core")'),
    ('"версия_ядра"', '"core_version"'),
    ('"проблемы"', '"problems"'),
    ('"числа"', '"numbers"'),
    ('"готов"', '"ready"'),
    ('"файлов_ядра"', '"core_files"'),
    ('"записей_в_базе"', '"records_in_base"'),
    ('"документов_в_базе"', '"documents_in_base"'),
    ('"документов_в_каталоге"', '"documents_in_catalog"'),
    ('"приложений_с_таблицами"', '"appendices_with_tables"'),
    ('"приложений"', '"appendices"'),
    ('pack_data.get("обязательные_данные")', 'pack_data.get("required_data")'),
    ('"файлы"', '"files"'),
]

APP_PAIRS = [
    ('pack.get("имя_набора", "")', 'pack.get("pack_name", "")'),
    ('pack.get("сектор", "")', 'pack.get("sector", "")'),
    ('pack.get("версия_набора", 0)', 'pack.get("pack_version", 0)'),
    ('(pack.get("ядро") or {}).get("версия_ядра", 0)',
     '(pack.get("core") or {}).get("core_version", 0)'),
]


def patch(path, pairs):
    source = io.open(path, encoding="utf-8").read()
    for old, new in pairs:
        count = source.count(old)
        if count == 0:
            print("   НЕ НАЙДЕНО:", path, "|", old[:70])
        source = source.replace(old, new)
    io.open(path, "w", encoding="utf-8", newline="\n").write(source)


patch("schema.py", SCHEMA_PAIRS)
patch("app.py", APP_PAIRS)
print("готово")
