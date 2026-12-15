# -*- coding: utf-8 -*-
"""Разбор приложений из PDF: замер возможностей (30.11.2026).

Проверяем: находится ли заголовок «ПРИЛОЖЕНИЕ № N», распознаются ли таблицы
встроенным средством pymupdf (find_tables), и сколько строк/колонок получается.
"""
import pathlib
import re
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import pymupdf        # noqa: E402

ПАПКА = pathlib.Path(r"C:\Users\w4000\EIW_ЛАБ\english\data\laws")
НАЧАЛО = re.compile(r'(?i)^\s*"?\s*ПРИЛОЖЕНИЕ\s*(?:N|№)\s*(\d+(?:\.\d+)?)')

for имя in ("order_energy_2234_2024.pdf", "order_construction_726_2025_official.pdf"):
    путь = ПАПКА / имя
    документ = pymupdf.open(путь)
    print("=== %s (%d страниц)" % (имя, документ.page_count))
    всего_таблиц, всего_строк = 0, 0
    for номер, страница in enumerate(документ, 1):
        текст = страница.get_text() or ""
        заголовок = НАЧАЛО.search(текст)
        try:
            найденные = страница.find_tables()
        except Exception as ошибка:      # noqa: BLE001
            print("   стр.%-3d find_tables упал: %s" % (номер, ошибка))
            найденные = type("Т", (), {"tables": []})()
        таблиц = len(getattr(найденные, "tables", []))
        всего_таблиц += таблиц
        строк = 0
        колонок = 0
        for таблица in getattr(найденные, "tables", []):
            данные = таблица.extract()
            строк = max(строк, len(данные))
            колонок = max(колонок, max((len(строка) for строка in данные), default=0))
            всего_строк += len(данные)
        if заголовок or таблиц:
            print("   стр.%-3d приложение: %-6s таблиц %d | самая: строк %-3d колонок %d | знаков %d"
                  % (номер, (заголовок.group(1) if заголовок else "—"), таблиц, строк, колонок,
                     len(текст)))
    print("   ИТОГО таблиц %d, строк %d" % (всего_таблиц, всего_строк))
    документ.close()
    print()
