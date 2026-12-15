# -*- coding: utf-8 -*-
"""Проверка страницы «Сверка квитанции» на настоящем файле (30.11.2026).

Файл берём по адресу, который назвал пользователь; никуда не копируем.
Проверяем: страницы собираются без ошибок, разбор квитанции даёт сходимость.
"""
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from streamlit.testing.v1 import AppTest      # noqa: E402

import receipt                                 # noqa: E402

ПУТЬ = (r"C:\Users\w4000\CrossDevice\M2003J15SC (2)\storage\DCIM\Camera"
        r"\IMG_20261130_143455.jpg")

тест = AppTest.from_file("app.py", default_timeout=300)
тест.query_params["page"] = "check"
тест.run()
print("страница check: ошибок", len(тест.exception), "| загрузчиков файла",
      len(тест.get("file_uploader")))
for ошибка in тест.exception[:1]:
    print("   ", ошибка.value[:300])

# повторный разбор того же файла — сверяем числа
import recognition                             # noqa: E402

текст, угол = recognition.read_page_best(ПУТЬ)
поле = receipt.parse_receipt(текст)
проверки = поле["checks"]
print("\nповорот:", угол, "| знаков:", len(текст))
print("период:", поле["period"], "| площадь:", поле["area_room"],
      "| проживающих:", поле["residents"])
print("услуг:", проверки["services_found"],
      "| сходится объём × тариф:", проверки["services_consistent"])
print("сумма услуг: %.2f | итог в документе: %.2f | разница: %.2f | итог сходится: %s"
      % (проверки["services_total"], проверки["document_total"] or 0,
         проверки["difference"] or 0, проверки["total_consistent"]))
for строка in receipt.services_table(поле):
    print("   ", строка)
