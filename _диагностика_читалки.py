# -*- coding: utf-8 -*-
"""Диагностика: почему HTML читалки стал короче (29.11.2026)."""
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import laws          # noqa: E402
import reader        # noqa: E402

entry = next(item for item in laws.CATALOG if item["file"] == "pp_170_2003.txt")
model = laws.details(entry)
html = reader.reader_page(entry, model, "", 16)
print("знаков:", len(html))
МЕТКИ = ('<p class="ln"', "<p ", '<li><a href="#line-', 'table class="law"', '<pre class="form"',
         "<div", "<span")
for метка in МЕТКИ:
    print("%-26s %d" % (метка, html.count(метка)))
print("строк текста в законе:", len(laws.text_lines(entry)))
print("строк «rows» в реквизитах:", len(model["rows"]))
print("первые 200 знаков body:", html[html.find("<body>"):html.find("<body>") + 200].replace("\n", " "))
