# -*- coding: utf-8 -*-
"""Проверка после чистки: читалка 354 на месте, бланки собираются (29.11.2026)."""
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import blanks        # noqa: E402
import laws          # noqa: E402
import reader        # noqa: E402

for файл in ("pp_354_2011.txt", "pp_170_2003.txt", "pp_491_2006.txt"):
    entry = next(item for item in laws.CATALOG if item["file"] == файл)
    html = reader.reader_page(entry, laws.details(entry), "", 16)
    бланки = blanks.blanks_page(entry)
    print("%-22s читалка %7d знаков, таблиц %2d | бланки %6d знаков, листов %2d, таблиц %2d"
          % (файл, len(html), html.count('table class="law"'), len(бланки),
             бланки.count('class="sheet"'), бланки.count('<table class="form">')))
    print("   чужой сайт в читалке:", html.count("kontur") + html.count("legalacts")
          + html.count("sudact"), "| слово «Контур»:", html.count("Контур"))
