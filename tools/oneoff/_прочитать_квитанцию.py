# -*- coding: utf-8 -*-
"""Чтение квитанции с фото (30.11.2026, адрес файла назван пользователем).

Файл не копируем: читаем по указанному адресу. Личные данные в отчёт не выводим —
показываем с маской (правило дома о Пдн).
"""
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import recognition       # noqa: E402

ПУТЬ = r"C:\Users\w4000\CrossDevice\M2003J15SC (2)\storage\DCIM\Camera\IMG_20261130_143455.jpg"

print("Тесеракт:", recognition.tesseract_path())
текст, угол = recognition.read_page_best(ПУТЬ)
print("лучший поворот:", угол, "| знаков:", len(текст), "| строк:",
      len([строка for строка in текст.splitlines() if строка.strip()]))
print("качество (оценка модуля):", recognition.quality(текст))
print()
print("=== РАСПОЗНАННЫЙ ТЕКСТ ===")
for номер, строка in enumerate(текст.splitlines(), 1):
    if строка.strip():
        print("%3d| %s" % (номер, строка.strip()[:120]))
