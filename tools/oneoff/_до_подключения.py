# -*- coding: utf-8 -*-
"""Диагностика «до подключения»: что сейчас даёт core.extract_fields на фото квитанции.

Пишет текст распознавания в temp, чтобы не гонять OCR повторно, и печатает:
  * QR-коды на снимке;
  * поля, которые нашёл core.extract_fields;
  * черновик акта, который скачивает пользователь.
"""
import os
import sys
import tempfile

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import codes
import core
import recognition

PHOTO = (r"C:\Users\w4000\CrossDevice\M2003J15SC (2)\storage\DCIM\Camera"
         r"\IMG_20261130_143455.jpg")
CACHE = os.path.join(tempfile.gettempdir(), "kvitanciya_tekst.txt")

if os.path.exists(CACHE):
    text = open(CACHE, encoding="utf-8").read()
else:
    text, angle = recognition.read_page_best(PHOTO)
    with open(CACHE, "w", encoding="utf-8") as handle:
        handle.write(text)
    print("распознано заново, знаков:", len(text))

print("знаков в тексте:", len(text))
found = codes.find_codes(PHOTO)
print("\nQR-коды на снимке:", len(found))
for item in found:
    print("   формат:", item["format"], "| начало:", item["text"][:160])
    print("   целиком:", item["text"][:400])

fields = core.extract_fields([{"page": 1, "text": text}], core.document_type(text))
print("\nполя core.extract_fields:", len(fields))
for field in fields:
    print("   %-34s %s" % (field["field"], str(field["value"])[:70]))

act = core.build_act_text(fields, "квитанция (фото)")
print("\n--- ЧЕРНОВИК АКТА (как сейчас) ---")
print(act)
