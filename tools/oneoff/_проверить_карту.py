# -*- coding: utf-8 -*-
"""Проверка карты сайта: плитки, номера, адреса (30.11.2026)."""
import re
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import sitemap      # noqa: E402

разметка = sitemap.map_html()
print("плиток:", разметка.count('class="tile"'))
print("ссылок, открывающих страницу целиком:", разметка.count('target="_top"'))
print("номера страниц:", re.findall(r'<span class="num">(\d+)</span>', разметка))
print("адреса:", re.findall(r'href="\?page=([a-z]+)"', разметка))
print("значков роли — УК:", разметка.count('<span class="who">УК</span>'),
      "| С:", разметка.count('<span class="who">С</span>'))
print("только для собственника, плиток:", sitemap.map_html(only="собственник").count('class="tile"'))
print("только для УК, плиток:", sitemap.map_html(only="ук").count('class="tile"'))
