# -*- coding: utf-8 -*-
"""Аудит 07.12.2026, пункт 15: добрать полные названия форм ОКУД с той же публикации.

Страница-источник сохранена рядом: `_okud_страница.html` (печатная версия ОК 011-93,
sudact.ru — тот же адрес, что записан в поле origin файла данных).

Что делает: разбирает строки таблицы «код | уровень | название | …», собирает полные
названия (на сайте они целиком, а в прежнем файле обрезаны на 150 знаках) и сравнивает
с текущим `data/okud_codes.json`. По умолчанию только показывает разницу; с ключом
--write переписывает файл данных.
"""
import html
import io
import json
import re
import sys

PAGE = "_okud_страница.html"
DATA = "data/okud_codes.json"

CELL = re.compile(r'<td[^>]*>(.*?)</td>', re.S)
TAG = re.compile(r"<[^>]+>")
CODE = re.compile(r"^\d{7}$")


def cell_text(cell):
    """Текст ячейки без тегов, с раскрытыми сущностями HTML."""
    return html.unescape(re.sub(r"\s+", " ", TAG.sub(" ", cell))).strip()


def parse_page(path):
    """{код: название} из строк таблицы: первый столбец — код, третий — название."""
    text = io.open(path, encoding="utf-8", errors="replace").read()
    found = {}
    for row in re.findall(r"<tr[^>]*>(.*?)</tr>", text, re.S):
        cells = [cell_text(cell) for cell in CELL.findall(row)]
        if len(cells) < 3 or not CODE.match(cells[0]):
            continue
        name = cells[2]
        if not name:
            continue
        code = cells[0]
        # если код встретился дважды — берём более полное название
        if code not in found or len(name) > len(found[code]):
            found[code] = name
    return found


def main():
    fresh = parse_page(PAGE)
    current = json.load(io.open(DATA, encoding="utf-8"))
    codes = current["codes"]
    print("на странице кодов:", len(fresh))
    print("в файле данных:   ", len(codes))
    missing = [code for code in codes if code not in fresh]
    extra = [code for code in fresh if code not in codes]
    print("нет на странице:  ", len(missing))
    print("новых (нет в файле):", len(extra))
    longer = [code for code in codes if code in fresh and len(fresh[code]) > len(codes[code])]
    shorter = [code for code in codes if code in fresh and len(fresh[code]) < len(codes[code])]
    print("названия длиннее: ", len(longer))
    print("названия короче:  ", len(shorter))
    for code in longer[:5]:
        print("   %s: было %d знаков, станет %d" % (code, len(codes[code]), len(fresh[code])))
    still_cut = [code for code, name in fresh.items() if name.rstrip().endswith((",", ";", ":"))]
    print("обрезанных на странице:", len(still_cut))
    if "--write" not in sys.argv:
        print("\nэто только показ: запустите с --write, чтобы переписать data/okud_codes.json")
        return
    merged = dict(codes)
    for code, old in codes.items():
        fresh_name = fresh.get(code)
        if not fresh_name:
            continue                                  # кода нет на странице — оставляем как есть
        # прежняя запись иногда несёт код формы в скобках: «Личная карточка (Т-2)».
        # На странице этого нет — сохраняем, чтобы не потерять полезное.
        tail = re.search(r"\s*\((?:[^()]{1,20})\)\s*$", old)
        candidate = fresh_name
        if tail and tail.group(0).strip() not in fresh_name:
            candidate = fresh_name + " " + tail.group(0).strip()
        if len(old) < 150 and len(candidate) < len(old):
            candidate = old                          # короткое, но полное название не ухудшаем
        merged[code] = candidate
    merged.update({code: fresh[code] for code in extra})
    notes = current.get("notes", {})
    for code in list(notes):
        if "Пояснения:" in merged.get(code, ""):
            name, note = merged[code].split("Пояснения:", 1)
            merged[code] = name.strip()
            notes[code] = "Пояснения:" + note
    current["codes"] = merged
    current["count"] = len(merged)
    current["truncated"] = sorted(code for code, name in merged.items()
                                  if name.rstrip().endswith((",", ";", ":")))
    current["notes"] = notes
    current["collected_from"] = ("полные названия взяты с той же публикации ОК 011-93 "
                                 "(печатная версия), 07.12.2026")
    io.open(DATA, "w", encoding="utf-8", newline="\n").write(
        json.dumps(current, ensure_ascii=False, indent=1))
    print("\nзаписано: кодов %d, обрезанных %d" % (current["count"], len(current["truncated"])))


if __name__ == "__main__":
    main()
