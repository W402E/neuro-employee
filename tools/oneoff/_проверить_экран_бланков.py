# -*- coding: utf-8 -*-
"""Проверка экрана бланков после правок (30.11.2026): один лист, одна кнопка, возврат к законам."""
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import blanks        # noqa: E402
import laws          # noqa: E402

entry = next(item for item in laws.CATALOG if item["file"] == "pp_170_2003.txt")

список = blanks.appendix_list(entry)
print("приложений для выбора:", len(список))
for запись in список:
    print("   № %-5s таблица: %-5s | %s"
          % (запись["number"], "да" if запись["has_table"] else "нет", запись["title"][:70]))

лист = blanks.one_page(entry, "3")
print("\nлист одного приложения: %d знаков" % len(лист))
print("   панели «Печать» нет:", "window.print()" not in лист)
print("   листов на странице:", лист.count('class="sheet"'))
print("   служебных фраз нет:", "нет таблицы" not in лист)

for номер in ("3", "4", "9"):
    html = blanks.single_html(entry, номер)
    pdf = blanks.single_pdf(entry, номер)
    print("   № %-3s HTML %6d знаков | PDF %7d байт | имя: %s"
          % (номер, len(html), len(pdf or b""), blanks.file_name(entry, номер, "pdf")[:60]))

print("\nвсе приложения одним файлом: %d знаков, листов %d"
      % (len(blanks.all_html(entry)), blanks.all_html(entry).count('page-break-after')))
