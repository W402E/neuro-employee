# -*- coding: utf-8 -*-
"""Подробности ошибок на страницах home / law / blanks (30.11.2026)."""
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from streamlit.testing.v1 import AppTest      # noqa: E402

for ключ in ("home", "law", "blanks"):
    тест = AppTest.from_file("app.py", default_timeout=300)
    if ключ != "home":
        тест.query_params["page"] = ключ
    тест.run()
    print("=== %s — ошибок %d" % (ключ, len(тест.exception)))
    for ошибка in тест.exception[:1]:
        текст = ошибка.value
        print(текст[-1500:])
    print()
