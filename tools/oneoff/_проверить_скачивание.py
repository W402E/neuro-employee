# -*- coding: utf-8 -*-
"""Проверка скачивания бланков: PDF и HTML без лишних фраз (29.11.2026)."""
import pathlib
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import blanks        # noqa: E402
import laws          # noqa: E402

ВЫХОД = pathlib.Path(r"C:\Users\w4000\EIW_ЛАБ\english\_проверка_скачивания")
ВЫХОД.mkdir(exist_ok=True)

ЗАПРЕЩЁННЫЕ = ("нет таблицы", "только текст", "Печать", "листов:", "не найдено")

entry = next(item for item in laws.CATALOG if item["file"] == "pp_170_2003.txt")
print("приложения Правил 170:", blanks.appendix_list(entry))
print()

проверено = 0
for номер in ("3", "5", "4", "9"):
    приложение = blanks.find_appendix(entry, номер)
    if приложение is None:
        print("нет приложения", номер)
        continue
    разметка = blanks.single_html(entry, номер)
    имя_файла = blanks.file_name(entry, номер, "html")
    (ВЫХОД / имя_файла).write_text(разметка, encoding="utf-8")
    лишние = [фраза for фраза in ЗАПРЕЩЁННЫЕ if фраза in разметка]
    pdf = blanks.single_pdf(entry, номер)
    имя_pdf = blanks.file_name(entry, номер, "pdf")
    if pdf:
        (ВЫХОД / имя_pdf).write_bytes(pdf)
    print("приложение %-3s HTML %6d знаков | PDF %s | лишние фразы: %s"
          % (номер, len(разметка), ("%d байт" % len(pdf)) if pdf else "НЕ СОБРАЛСЯ",
             лишние or "нет"))
    print("        файлы:", имя_файла[:70], "|", имя_pdf[:70])
    проверено += 1

print("\nпроверено бланков:", проверено)

if (ВЫХОД / blanks.file_name(entry, "3", "pdf")).exists():
    import pymupdf                             # noqa: PLC0415

    путь = ВЫХОД / blanks.file_name(entry, "3", "pdf")
    документ = pymupdf.open(путь)
    print("\nPDF приложения 3: страниц", документ.page_count,
          "| размер листа", [round(значение) for значение in документ[0].rect][2:])
    текст = документ[0].get_text()
    документ.close()
    print("в PDF есть «ЖУРНАЛ»:", "ЖУРНАЛ" in текст)
    print("в PDF есть «Дата и вид осмотра»:", "Дата и вид осмотра" in текст)
    print("в PDF есть «нет таблицы»:", "нет таблицы" in текст)
    print("первые 200 знаков PDF:", текст[:200].replace("\n", " "))
