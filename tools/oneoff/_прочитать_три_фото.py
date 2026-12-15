# -*- coding: utf-8 -*-
"""Прочитать три новых фото пользователя и понять, что на них (02.12.2026).

Файлы не копируем: читаем по указанным адресам. Личные данные в отчёт не выводим.
"""
import pathlib
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import recognition      # noqa: E402
import receipt          # noqa: E402

ФОТО = [
    r"C:\Users\w4000\CrossDevice\M2003J15SC (2)\storage\DCIM\Camera\IMG_20261202_202227.jpg",
    r"C:\Users\w4000\CrossDevice\M2003J15SC (2)\storage\DCIM\Camera\IMG_20261202_202328.jpg",
    r"C:\Users\w4000\CrossDevice\M2003J15SC (2)\storage\DCIM\Camera\IMG_20261202_202304.jpg",
]

for путь in ФОТО:
    файл = pathlib.Path(путь)
    print("=" * 70)
    if not файл.exists():
        print("НЕТ ФАЙЛА:", файл.name)
        continue
    print("%s — %.1f КБ" % (файл.name, файл.stat().st_size / 1024))
    текст, угол = recognition.read_page_best(str(файл))
    строки = [строка.strip() for строка in текст.splitlines() if строка.strip()]
    print("поворот %d | знаков %d | строк %d" % (угол, len(текст), len(строки)))
    print("--- первые 25 строк ---")
    for строка in строки[:25]:
        print("   ", строка[:120])
    поле = receipt.parse_receipt(текст)
    проверки = поле.get("проверки") or {}
    print("--- признаки квитанции ---")
    print("   период:", поле["период"], "| всего начислено:", поле["всего_начислено"],
          "| итого:", поле["итого_к_оплате"])
    print("   услуг найдено: %s | сходится объём×тариф: %s | итог сходится: %s"
          % (проверки.get("услуг_найдено"), проверки.get("услуг_сходится_объём_на_тариф"),
             проверки.get("итог_сходится")))
    print()
