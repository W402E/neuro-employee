# -*- coding: utf-8 -*-
"""Проверка дерева сайта (30.11.2026)."""
import re
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import sitemap       # noqa: E402

for размер in ("middle", "tall"):
    разметка = sitemap.tree_html(size=размер)
    print("размер %-7s: знаков %5d | раскрывашек %d | ссылок %d"
          % (размер, len(разметка), разметка.count("<details"),
             разметка.count('href="?page=')))
    print("   адреса:", re.findall(r'href="\?page=([a-z]+)"', разметка))
    print("   стиль внутри:", "<style>" in разметка, "| высота задана:", размер in разметка)
