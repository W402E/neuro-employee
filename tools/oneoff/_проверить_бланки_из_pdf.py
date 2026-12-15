# -*- coding: utf-8 -*-
"""Проверка бланков из PDF: сборка листа и скачивание (30.11.2026)."""
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import blanks        # noqa: E402
import laws          # noqa: E402

for подпись in ("2234", "726/пр"):
    entry = next(item for item in laws.CATALOG if подпись in item["short"])
    файл = entry["file"]
    список = blanks.appendix_list(entry)
    print("=== %s — приложений %d" % (файл, len(список)))
    for запись in список:
        print("   № %-12s таблица: %-4s таблиц %-2d | %s"
              % (запись["number"], "да" if запись["has_table"] else "нет", запись["tables"],
                 запись["title"][:60]))
    if список:
        номер = список[0]["number"]
        html = blanks.single_html(entry, номер)
        pdf = blanks.single_pdf(entry, номер)
        print("   первый бланк: HTML %d знаков | PDF %s"
              % (len(html), ("%d байт" % len(pdf)) if pdf else "НЕ СОБРАЛСЯ"))
        print("   имя файла:", blanks.file_name(entry, номер, "pdf")[:80])
        print("   служебных фраз нет:", "нет таблицы" not in html)
    print()

