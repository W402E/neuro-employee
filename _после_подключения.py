# -*- coding: utf-8 -*-
"""Проверка «после подключения»: акт по новым правилам на фото квитанции (09.12.2026).

Берёт текст той же квитанции, QR-код и показывает два акта:
  * «до»  — core.extract_fields (старая логика);
  * «после» — doc_fields_overlay (приложение вызывает её на экране «Документ»).
Проверяет ожидания задания: дата из предупреждения исчезла, получатель из QR,
обрезанный адрес не показан.
"""
import os
import re
import sys
import tempfile

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import app        # noqa: E402 — берём ту же функцию, что вызывает экран
import codes      # noqa: E402
import core       # noqa: E402

PHOTO = (r"C:\Users\w4000\CrossDevice\M2003J15SC (2)\storage\DCIM\Camera"
         r"\IMG_20261130_143455.jpg")
CACHE = os.path.join(tempfile.gettempdir(), "kvitanciya_tekst.txt")


def mask(text):
    """Счёт — под маской: в отчёте полный номер не нужен."""
    return re.sub(r"\d{20}", lambda match: match.group(0)[:4] + "…" + match.group(0)[-4:], text)


text = open(CACHE, encoding="utf-8").read()
found = codes.find_codes(PHOTO)
qr_text = app._qr_text(found)
pages = [{"page": 1, "text": text}]
doc_type = core.document_type(text)

before = core.extract_fields(pages, doc_type)
extra = codes.parse_codes(found)
if extra:
    before = core.mark_values(before + extra)      # так же, как собирает экран
after = app.doc_fields_overlay(before, text, qr_text, doc_type)

act_before = core.build_act_text(before, "квитанция (фото)")
act_after = core.build_act_text(after, "квитанция (фото)")

print("=== АКТ ДО (старая логика) ===")
print(mask(act_before))
print("\n=== АКТ ПОСЛЕ (doc_fields) ===")
print(mask(act_after))

checks = [
    ("дата 06.05.2011 из предупреждения исчезла", "06.05.2011" not in act_after),
    ("дата 06.05.2011 была в старом акте", "06.05.2011" in act_before),
    ("получатель — ООО «Чернская тепловая компания»",
     "Чернская тепловая компания" in act_after),
    ("обрезанный адрес «помещения: п» не показан", "помещения: п" not in act_after),
    ("сумма 2 494,71 в акте", "2 494,71" in act_after),
    ("сырая строка QR в акт не попала", "ST00012" not in act_after),
    ("адрес появился (вторая строка)", "Заводская ул. 3, кв. 24" in act_after),
]
print("\n=== ПРОВЕРКИ ===")
failed = 0
for name, ok in checks:
    print("  %s %s" % ("ок  " if ok else "ПРОВАЛ", name))
    failed += 0 if ok else 1
print("\nпровалов:", failed)
raise SystemExit(1 if failed else 0)
