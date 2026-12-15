# -*- coding: utf-8 -*-
"""Проверка вертикального дерева: влезает ли в колонку (02.12.2026)."""
import re
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import sitemap       # noqa: E402

разметка = sitemap.chart_vertical(size="tall", title="Схема сайта")
print("версия модуля карты:", sitemap.VERSION)
print("знаков:", len(разметка))
print("блоков:", разметка.count('class="node'))
print("ссылок:", разметка.count('href="?page='))
print("уровней вложенности:", разметка.count("<ul>"))
print("высота 780 задана:", "height: 780px" in разметка)
print("вертикальные линии:", "border-left: 1px dashed" in разметка)
print("горизонтальные ветви:", "border-top: 1px dashed" in разметка)
адреса = re.findall(r'href="\?page=([a-z]+)"', разметка)
print("адреса:", адреса)

большая = sitemap.chart_vertical(size="tall", big=True, title="Нейро-сотрудник")
print("\nбольшая версия: знаков %d | блоков %d | ссылок %d"
      % (len(большая), большая.count('class="node'), большая.count('href="?page=')))
