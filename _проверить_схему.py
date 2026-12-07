# -*- coding: utf-8 -*-
"""Проверка схемы сайта блоками сверху вниз (30.11.2026)."""
import re
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import sitemap       # noqa: E402

for размер, большой in (("tall", False), ("tall", True), ("compact", True)):
    разметка = sitemap.chart_html(size=размер, big=большой, title="Схема сайта")
    print("размер %-8s %-6s: знаков %5d | блоков %2d | корень %d | групп %d | ссылок %2d"
          % (размер, "большая" if большой else "обычная", len(разметка),
             разметка.count('class="node'), разметка.count("node root"),
             разметка.count("node group"), разметка.count('href="?page=')))
    адреса = re.findall(r'href="\?page=([a-z]+)"', разметка)
    print("   адреса:", адреса)
    print("   уровней вложенности (ul):", разметка.count("<ul>"),
          "| линии-ветви в стиле:", "border-top: 2px solid" in разметка)
