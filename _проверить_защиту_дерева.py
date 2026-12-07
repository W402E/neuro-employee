# -*- coding: utf-8 -*-
"""Проверка защиты от старого модуля карты (30.11.2026).

Сайт упал с AttributeError, когда в памяти сервера остался старый `sitemap` без `tree_html`.
Проверяем три случая: свежий модуль, модуль без функции, и модуль с другой сигнатурой.
"""
import importlib
import sys
import types

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import app          # noqa: E402
import sitemap      # noqa: E402

print("1. свежий модуль: дерево собирается:",
      len(app.tree_markup()) > 100, "| знаков:", len(app.tree_markup()))

свежий = sitemap.tree_html
del sitemap.tree_html
print("2. модуль без tree_html: не падает:", app.tree_markup() == "",
      "| вернулось пусто:", app.tree_markup() == "")
sitemap.tree_html = lambda: "<div>старая сигнатура</div>"
print("3. другая сигнатура: не падает:", isinstance(app.tree_markup(), str),
      "| получили:", app.tree_markup()[:30])
sitemap.tree_html = свежий
print("4. после возврата функции: дерево снова работает:", len(app.tree_markup()) > 100)
print("\nВЕРСИЯ модуля карты:", getattr(sitemap, "VERSION", "нет"))
