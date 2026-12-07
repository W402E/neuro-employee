# -*- coding: utf-8 -*-
"""Где ещё остался чужой адрес в читалке (29.11.2026)."""
import re
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import laws          # noqa: E402
import reader        # noqa: E402

for файл in ("pp_170_2003.txt", "pp_491_2006.txt"):
    entry = next(item for item in laws.CATALOG if item["file"] == файл)
    html = reader.reader_page(entry, laws.details(entry), "", 16)
    print("===", файл)
    for match in re.finditer(r"kontur|legalacts|sudact", html):
        начало = max(0, match.start() - 120)
        print("   ...", html[начало:match.end() + 120].replace("\n", " "))
