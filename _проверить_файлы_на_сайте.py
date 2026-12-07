# -*- coding: utf-8 -*-
"""Проверка, что сайт получил свежие файлы (30.11.2026, после сбоя AttributeError)."""
import sys
import urllib.request

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import random

СВЕЖИЙ = "?nocache=%d" % random.randint(1, 10 ** 6)


def скачать(имя):
    адрес = ("https://raw.githubusercontent.com/W402E/neuro-employee/main/%s%s"
             % (имя, СВЕЖИЙ))
    with urllib.request.urlopen(адрес, timeout=90) as ответ:
        return ответ.read().decode("utf-8", "replace")


sitemap_текст = скачать("sitemap.py")
app_текст = скачать("app.py")
print("sitemap.py: %d знаков | tree_html: %s | VERSION 3: %s"
      % (len(sitemap_текст), "def tree_html" in sitemap_текст, "VERSION = 3" in sitemap_текст))
print("app.py: %d знаков | show_tree: %s | защита tree_markup: %s"
      % (len(app_текст), "def show_tree" in app_текст, "def tree_markup" in app_текст))
print("\nвывод: %s" % ("оба файла свежие — сайту нужен перезапуск (Ctrl+F5)"
                       if ("def tree_html" in sitemap_текст and "def show_tree" in app_текст)
                       else "ФАЙЛЫ НЕ ОБНОВИЛИСЬ — проверить заливку"))
