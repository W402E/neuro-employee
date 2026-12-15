# -*- coding: utf-8 -*-
"""Проверка бланков: числа, шапки, пустые строки (29.11.2026)."""
import re
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import blanks       # noqa: E402
import laws         # noqa: E402

for entry in laws.CATALOG:
    приложения = blanks.parse_appendices(entry)
    с_таблицами = [item for item in приложения if item["tables"]]
    if not приложения:
        continue
    print("=== %s — приложений %d, с таблицами %d"
          % (entry["label"][:56], len(приложения), len(с_таблицами)))
    for приложение in приложения:
        if not приложение["tables"]:
            continue
        rows = приложение["tables"][0]
        шапка, данные = blanks._split_header(rows)
        ширина = max(len(row) for row in rows)
        print("   N %-4s строк %-3d колонок %-2d шапка %d | заголовок: %s"
              % (приложение["number"], len(rows), ширина, len(шапка),
                 " / ".join(приложение["heading"][1:3])[:52]))
        if шапка:
            print("        шапка: %s" % " | ".join(шапка[-1])[:96])
        if данные:
            print("        первая строка данных: %s" % " | ".join(данные[0])[:96])

print("\n=== HTML: что получилось ===")
entry = next(item for item in laws.CATALOG if item["file"] == "pp_170_2003.txt")
html = blanks.blanks_page(entry)
print("страниц (листов):", html.count('class="sheet"'))
print("таблиц:", html.count('<table class="form">'))
print("пустых клеток для заполнения:", html.count("<td>&nbsp;</td>"))
print("слова «бланк»:", html.count("бланк:"))
print("thead:", html.count("<thead>"), "| tbody:", html.count("<tbody>"))
print("размер HTML:", len(html), "знаков")

entry354 = next(item for item in laws.CATALOG if item["file"] == "pp_354_2011.txt")
html354 = blanks.blanks_page(entry354)
print("\n354: листов", html354.count('class="sheet"'), "| таблиц", html354.count('<table class="form">'))

открыть = open("_бланки_170.html", "w", encoding="utf-8")
открыть.write(html)
открыть.close()
print("\nфайл для просмотра: _бланки_170.html")
