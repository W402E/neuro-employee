# -*- coding: utf-8 -*-
"""Разовый скрипт аудита 07.12.2026: убрать мёртвые копии читалки закона и неиспользуемые функции.

Удаляет из app.py только блоки, у которых нет ни одного вызова (проверено поиском):
  * 888-1032 — второй LAW_TEXT_TEMPLATE, is_table_line, law_table_html, law_text_body,
    law_text_page, render_law_text (живая читалка — reader.py);
  * 766-808  — первый LAW_TEXT_TEMPLATE (его молча затирал второй);
  * 623-627  — law_page_total;
  * 440-446  — badge;
  * 422-438  — zoom_crop.
"""
import io

PATH = "app.py"
EXPECTED_LINES = 2253        # исходная длина файла ДО правки

with io.open(PATH, encoding="utf-8") as handle:
    lines = handle.read().split("\n")

# Защита от повторного запуска: после первой правки номера строк сдвинулись,
# и второй прогон удалил бы уже не то. Скрипт разовый.
if len(lines) != EXPECTED_LINES:
    raise SystemExit("app.py уже изменён (строк %d вместо %d) — скрипт разовый, повторно не запускать"
                     % (len(lines), EXPECTED_LINES))

RANGES = [(888, 1032), (766, 808), (623, 627), (440, 446), (422, 438)]

for start, end in RANGES:
    print("удаляю %d-%d: %r ... %r"
          % (start, end, lines[start - 1].strip()[:60], lines[end - 1].strip()[:60]))

for start, end in RANGES:
    del lines[start - 1:end]

with io.open(PATH, "w", encoding="utf-8", newline="\n") as handle:
    handle.write("\n".join(lines))

print("строк было 2253, стало", len(lines))
