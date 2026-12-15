# -*- coding: utf-8 -*-
"""Проверка интеграции: картинка с таблицей → экран «Документ» (08.12.2026).

Прогон без браузера: Streamlit AppTest загружает сгенерированную картинку таблицы,
экран «Документ» должен показать блок «Таблица: N строк × M столбцов» и кнопку CSV.
"""
import os
import sys
import tempfile

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from streamlit.testing.v1 import AppTest      # noqa: E402

import table_grid                             # noqa: E402

folder = tempfile.mkdtemp(prefix="grid_ui_")
image_path = os.path.join(folder, "table.png")
table_grid.make_sample(image_path)
with open(image_path, "rb") as handle:
    payload = handle.read()

test = AppTest.from_file("app.py", default_timeout=300)
test.run()
print("шаг 1 (главная): ошибок", len(test.exception))

test.radio[0].set_value("Файл")
test.run()
print("шаг 2 (выбран файл): ошибок", len(test.exception),
      "| загрузчиков", len(test.file_uploader))

test.file_uploader[0].set_value(("table.png", payload, "image/png"))
test.run()
errors = [item.value for item in test.exception]
print("шаг 3 (картинка загружена): ошибок", len(errors))
for error in errors[:3]:
    print("   ", error[:200])

texts = [item.value for item in test.markdown]
found_block = [text for text in texts if "Таблица:" in text]
print("блок таблицы:", found_block[0] if found_block else "НЕ НАЙДЕН")
print("таблиц на экране:", len(test.table))
for item in test.table[:1]:
    print("   первая строка:", item.value[:3] if hasattr(item, "value") else item)
downloads = [item.label for item in test.get("download_button")]
print("кнопки скачивания:", downloads)
csv_buttons = [label for label in downloads if "CSV" in label]
print("ИТОГ:", "ок" if found_block and csv_buttons and not errors else "ПРОВАЛ")
