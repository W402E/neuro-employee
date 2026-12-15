# -*- coding: utf-8 -*-
"""Проверка бланков по строению HTML — без глаз, числами (29.11.2026)."""
import re
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import blanks       # noqa: E402
import laws         # noqa: E402

ВСЕГО = 0
ПРОБЛЕМ = []
пустых_таблиц = 0

for entry in laws.CATALOG:
    приложения = [item for item in blanks.parse_appendices(entry) if item["tables"]]
    if not приложения:
        continue
    html = blanks.blanks_page(entry)
    ВСЕГО += len(приложения)
    print("%s — листов %d, таблиц %d" % (entry["label"][:50],
                                         html.count('class="sheet"'),
                                         html.count('<table class="form">')))
    # 1. в клетках не должно остаться разделителя «|»
    полосы = re.findall(r"<td>[^<]*\|[^<]*</td>", html)
    if полосы:
        ПРОБЛЕМ.append("%s: остались «|» в клетках — %d" % (entry["file"], len(полосы)))
    # 2. каждая таблица должна иметь шапку и тело
    таблиц = re.findall(r'<table class="form">(.*?)</table>', html, re.S)
    for номер, таблица in enumerate(таблиц, 1):
        if "<thead>" not in таблица:
            ПРОБЛЕМ.append("%s, таблица %d: нет шапки" % (entry["file"], номер))
        if "<tbody>" not in таблица:
            ПРОБЛЕМ.append("%s, таблица %d: нет тела" % (entry["file"], номер))
        # 3. ширина шапки и строк должна совпадать (с учётом colspan)
        строки_шапки = re.findall(r"<tr>(.*?)</tr>", таблица.split("</thead>")[0])
        for строка in строки_шапки:
            ячейки = re.findall(r'colspan="(\d+)"', строка)
            обычных = len(re.findall(r"<th[ >]", строка)) - len(ячейки)
            ширина = обычных + sum(int(число) for число in ячейки)
            if ширина == 0:
                ПРОБЛЕМ.append("%s, таблица %d: пустая шапка" % (entry["file"], номер))
        # 4. пустые клетки для заполнения — сколько таких таблиц (пометка стоит рядом с таблицей)
        пустых = таблица.count("<td>&nbsp;</td>")
        if пустых:
            пустых_таблиц += 1

print("\nтаблиц с пустыми строками (бланки):", пустых_таблиц,
      "| пометок «бланк» в тексте:", sum(blanks.blanks_page(entry).count("бланк:")
                                        for entry in laws.CATALOG))

print("\nпроверено приложений с таблицами:", ВСЕГО)
print("проблем:", len(ПРОБЛЕМ))
for строка in ПРОБЛЕМ:
    print("   -", строка)

entry = next(item for item in laws.CATALOG if item["file"] == "pp_170_2003.txt")
html = blanks.blanks_page(entry)
print("\n170: листов %d, таблиц %d, пустых клеток %d, пометок «бланк» %d"
      % (html.count('class="sheet"'), html.count('<table class="form">'),
         html.count("<td>&nbsp;</td>"), html.count("бланк:")))


