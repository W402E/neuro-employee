# -*- coding: utf-8 -*-
r"""SCHEMA — сигнатура платформы: ядро одно, набор данных сменный (29.11.2026).

Слово пользователя: «хотелось бы универсальную платформу: заменив базу, работать с другими
секторами — библиотека, офис. Нужна сигнатура основной части и то, что прикрепляется».

Как это устроено:
  * **ядро** — модули (`app.py`, `core.py`, `reader.py`, `blanks.py`, `title_page.py`,
    `check_base.py`, `laws.py`, и этот файл). При смене сектора не меняется;
  * **набор** — папка `data/` с манифестом `data/схема.json`. Меняется целиком;
  * `check()` сверяет набор с сигнатурой и говорит, чего не хватает — числами, без догадок.

Запуск для проверки набора:
    python schema.py
"""
import json
import os
import sys

MODULE_DIR = os.path.dirname(os.path.abspath(__file__))
SCHEMA_PATH = os.path.join(MODULE_DIR, "data", "схема.json")
DATA_DIR = os.path.join(MODULE_DIR, "data")

ОБЯЗАТЕЛЬНЫЕ_ПОЛЯ_ЗАПИСИ = ("document", "clause", "text")
ОБЯЗАТЕЛЬНЫЕ_ПОЛЯ_ДОКУМЕНТА = ("label", "file", "kind", "short", "topic")


def load_schema(path=SCHEMA_PATH):
    """Прочитать сигнатуру набора. Нет файла — вернуть пустую заготовку."""
    if not os.path.exists(path):
        return {"имя_набора": "", "сектор": "", "версия_набора": 0, "ядро": {}, "ошибка": "нет файла"}
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def _read_json(path):
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def check(pack_dir=DATA_DIR, schema_path=SCHEMA_PATH):
    """Сверить набор с сигнатурой. Возвращает отчёт: что есть, чего нет, сколько записей."""
    схема = load_schema(schema_path)
    отчёт = {"имя_набора": схема.get("имя_набора", ""), "сектор": схема.get("сектор", ""),
             "версия_набора": схема.get("версия_набора", 0),
             "ядро_версия": (схема.get("ядро") or {}).get("версия_ядра", 0),
             "проблемы": [], "числа": {}, "готов": False}

    # 1. файлы ядра на месте?
    отсутствуют = [имя for имя in (схема.get("ядро") or {}).get("файлы", [])
                   if not os.path.exists(os.path.join(MODULE_DIR, имя))]
    if отсутствуют:
        отчёт["проблемы"].append("в ядре нет файлов: %s" % ", ".join(отсутствуют))
    отчёт["числа"]["файлов_ядра"] = len((схема.get("ядро") or {}).get("файлы", [])) - len(отсутствуют)

    # 2. обязательные данные
    for путь, ожидаемое in (схема.get("обязательные_данные") or {}).items():
        полный = os.path.join(pack_dir, путь.replace("data/", "", 1))
        if not os.path.exists(полный):
            отчёт["проблемы"].append("нет данных: %s" % путь)
            continue
        if isinstance(ожидаемое, list):
            try:
                содержимое = _read_json(полный)
            except Exception as problem:      # noqa: BLE001
                отчёт["проблемы"].append("%s не читается: %s" % (путь, problem))
                continue
            нет_ключей = [ключ for ключ in ожидаемое if ключ not in содержимое]
            if нет_ключей:
                отчёт["проблемы"].append("%s: нет ключей %s" % (путь, ", ".join(нет_ключей)))

    # 3. база знаний: поля записей
    база = os.path.join(pack_dir, "knowledge_base.json")
    if os.path.exists(база):
        try:
            записи = _read_json(база).get("records", [])
        except Exception:      # noqa: BLE001
            записи = []
        отчёт["числа"]["записей_в_базе"] = len(записи)
        отчёт["числа"]["документов_в_базе"] = len({запись.get("document") for запись in записи})
        пустые = [запись for запись in записи
                  if any(not str(запись.get(поле, "")).strip() for поле in ОБЯЗАТЕЛЬНЫЕ_ПОЛЯ_ЗАПИСИ)]
        if пустые:
            отчёт["проблемы"].append("в базе %d записей с пустым полем" % len(пустые))

    # 4. документы законов: поля каталога
    try:
        import laws                           # noqa: PLC0415

        документы = laws.CATALOG
        отчёт["числа"]["документов_в_каталоге"] = len(документы)
        неполные = [документ.get("file", "?") for документ in документы
                    if any(not str(документ.get(поле, "")).strip()
                           for поле in ОБЯЗАТЕЛЬНЫЕ_ПОЛЯ_ДОКУМЕНТА)]
        if неполные:
            отчёт["проблемы"].append("в каталоге неполные записи: %s" % ", ".join(неполные))
    except Exception as problem:      # noqa: BLE001
        отчёт["проблемы"].append("каталог документов не прочитался: %s" % problem)

    # 5. бланки: собираются ли приложения
    try:
        import blanks                          # noqa: PLC0415
        import laws                            # noqa: PLC0415

        всего, с_таблицами = 0, 0
        for entry in laws.CATALOG:
            приложения = blanks.parse_appendices(entry)
            всего += len(приложения)
            с_таблицами += len([item for item in приложения if item["tables"]])
        отчёт["числа"]["приложений"] = всего
        отчёт["числа"]["приложений_с_таблицами"] = с_таблицами
    except Exception as problem:      # noqa: BLE001
        отчёт["проблемы"].append("бланки не собираются: %s" % problem)

    отчёт["готов"] = not отчёт["проблемы"]
    return отчёт


def summary(отчёт):
    """Короткая строка для экрана."""
    if отчёт["готов"]:
        return ("Набор «%s» (%s) готов: ядро версии %s, записей %s, документов %s."
                % (отчёт["имя_набора"], отчёт["сектор"], отчёт["ядро_версия"],
                   отчёт["числа"].get("записей_в_базе", 0),
                   отчёт["числа"].get("документов_в_каталоге", 0)))
    return ("Набор «%s» не готов: проблем %d — %s"
            % (отчёт["имя_набора"], len(отчёт["проблемы"]), "; ".join(отчёт["проблемы"][:3])))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    результат = check()
    print("НАБОР:", результат["имя_набора"], "|", результат["сектор"])
    print("готов:", результат["готов"], "| проблем:", len(результат["проблемы"]))
    for проблема in результат["проблемы"]:
        print("   -", проблема)
    print("\nчисла:")
    for ключ, значение in результат["числа"].items():
        print("   %-26s %s" % (ключ, значение))
    print("\n" + summary(результат))
