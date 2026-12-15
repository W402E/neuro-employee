# -*- coding: utf-8 -*-
"""Проверка: блок «Где закон требует документ» появился в читалке (29.11.2026)."""
import re
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import laws          # noqa: E402
import reader        # noqa: E402

for entry in laws.CATALOG:
    items = laws.document_forms(entry["file"], limit=4)
    кратко = ", ".join("%s — %s" % (item["clause"], item["form"]) for item in items)
    print("%-58s всего %2d | %s"
          % (entry["label"][:58], laws.document_forms_count(entry["file"]), кратко))

entry = next(item for item in laws.CATALOG if item["file"] == "pp_354_2011.txt")
html = reader.reader_page(entry, laws.details(entry), "", 16)
print("\nHTML читалки:", len(html), "знаков")
print("блок на месте:", "Где закон требует документ" in html)
счётчики = re.findall(r"Где закон требует документ \((\d+)\)", html)
print("счётчик в заголовке:", счётчики)
пункты = re.findall(r'<li><span class="key">([^<]+)</span> — ([^<]+)</li>', html)
print("пункты в блоке:")
for пункт in пункты:
    print("   ", пункт[0], "—", пункт[1])
