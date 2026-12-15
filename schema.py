# -*- coding: utf-8 -*-
r"""SCHEMA — сигнатура платформы: ядро одно, набор данных сменный (29.11.2026).

Слово пользователя: «хотелось бы универсальную платформу: заменив базу, работать с другими
секторами — библиотека, офис. Нужна сигнатура основной части и то, что прикрепляется».

Как это устроено:
  * **ядро** — модули (`app.py`, `core.py`, `reader.py`, `blanks.py`, `title_page.py`,
    `check_base.py`, `laws.py`, и этот файл). При смене сектора не меняется;
  * **набор** — папка `data/` с манифестом `data/schema.json`. Меняется целиком;
  * `check()` сверяет набор с сигнатурой и говорит, чего не хватает — числами, без догадок.

Запуск для проверки набора:
    python schema.py
"""
import json
import os
import sys

import settings

MODULE_DIR = os.path.dirname(os.path.abspath(__file__))
SCHEMA_PATH = os.path.join(settings.data_dir(), "schema.json")
DATA_DIR = settings.data_dir()

REQUIRED_RECORD_FIELDS = ("document", "clause", "text")
REQUIRED_DOC_FIELDS = ("label", "file", "kind", "short", "topic")


def load_schema(path=SCHEMA_PATH):
    """Прочитать сигнатуру набора. Нет файла — вернуть пустую заготовку."""
    if not os.path.exists(path):
        return {"pack_name": "", "sector": "", "pack_version": 0, "core": {}, "error": "нет файла"}
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def _read_json(path):
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def check(pack_dir=DATA_DIR, schema_path=SCHEMA_PATH):
    """Сверить набор с сигнатурой. Возвращает отчёт: что есть, чего нет, сколько записей."""
    pack_data = load_schema(schema_path)
    report = {"pack_name": pack_data.get("pack_name", ""), "sector": pack_data.get("sector", ""),
             "pack_version": pack_data.get("pack_version", 0),
             "core_version": (pack_data.get("core") or {}).get("core_version", 0),
             "problems": [], "numbers": {}, "ready": False}

    # 1. файлы ядра на месте?
    missing = [name for name in (pack_data.get("core") or {}).get("files", [])
                   if not os.path.exists(os.path.join(MODULE_DIR, name))]
    if missing:
        report["problems"].append("в ядре нет файлов: %s" % ", ".join(missing))
    report["numbers"]["core_files"] = len((pack_data.get("core") or {}).get("files", [])) - len(missing)

    # 2. обязательные данные
    for path_2, expected in (pack_data.get("required_data") or {}).items():
        full = os.path.join(pack_dir, path_2.replace("data/", "", 1))
        if not os.path.exists(full):
            report["problems"].append("нет данных: %s" % path_2)
            continue
        if isinstance(expected, list):
            try:
                content = _read_json(full)
            except Exception as problem:      # noqa: BLE001
                report["problems"].append("%s не читается: %s" % (path_2, problem))
                continue
            missing_keys = [key for key in expected if key not in content]
            if missing_keys:
                report["problems"].append("%s: нет ключей %s" % (path_2, ", ".join(missing_keys)))

    # 2б. справочник ОКУД: число в поле count должно совпадать с числом записей
    # (раньше это сверялось глазами, и расхождение могло пройти незамеченным).
    okud_path = os.path.join(pack_dir, "okud_codes.json")
    if os.path.exists(okud_path):
        try:
            okud = _read_json(okud_path)
            declared = okud.get("count")
            real = len(okud.get("codes") or {})
            if declared is not None and declared != real:
                report["problems"].append("okud_codes.json: count %s, а записей %s"
                                          % (declared, real))
            report["numbers"]["okud_codes"] = real
        except Exception as problem:      # noqa: BLE001
            report["problems"].append("okud_codes.json не читается: %s" % problem)

    # 3. база знаний: поля записей
    base = os.path.join(pack_dir, "knowledge_base.json")
    if os.path.exists(base):
        try:
            records = _read_json(base).get("records", [])
        except Exception:      # noqa: BLE001
            records = []
        report["numbers"]["records_in_base"] = len(records)
        report["numbers"]["documents_in_base"] = len({record.get("document") for record in records})
        empty = [record for record in records
                  if any(not str(record.get(field, "")).strip() for field in REQUIRED_RECORD_FIELDS)]
        if empty:
            report["problems"].append("в базе %d записей с пустым полем" % len(empty))

    # 4. документы законов: поля каталога
    try:
        import laws                           # noqa: PLC0415

        documents = laws.CATALOG
        report["numbers"]["documents_in_catalog"] = len(documents)
        incomplete = [document.get("file", "?") for document in documents
                    if any(not str(document.get(field, "")).strip()
                           for field in REQUIRED_DOC_FIELDS)]
        if incomplete:
            report["problems"].append("в каталоге неполные записи: %s" % ", ".join(incomplete))
    except Exception as problem:      # noqa: BLE001
        report["problems"].append("каталог документов не прочитался: %s" % problem)

    # 5. бланки: собираются ли приложения
    try:
        import blanks                          # noqa: PLC0415
        import laws                            # noqa: PLC0415

        total_count, with_tables = 0, 0
        for entry in laws.CATALOG:
            appendices = blanks.parse_appendices(entry)
            total_count += len(appendices)
            with_tables += len([item for item in appendices if item["tables"]])
        report["numbers"]["appendices"] = total_count
        report["numbers"]["appendices_with_tables"] = with_tables
    except Exception as problem:      # noqa: BLE001
        report["problems"].append("бланки не собираются: %s" % problem)

    report["ready"] = not report["problems"]
    return report


def summary(report):
    """Короткая строка для экрана."""
    if report["ready"]:
        return ("Набор «%s» (%s) готов: ядро версии %s, записей %s, документов %s."
                % (report["pack_name"], report["sector"], report["core_version"],
                   report["numbers"].get("records_in_base", 0),
                   report["numbers"].get("documents_in_catalog", 0)))
    return ("Набор «%s» не готов: проблем %d — %s"
            % (report["pack_name"], len(report["problems"]), "; ".join(report["problems"][:3])))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    result = check()
    print("НАБОР:", result["pack_name"], "|", result["sector"])
    print("готов:", result["ready"], "| проблем:", len(result["problems"]))
    for problem_2 in result["problems"]:
        print("   -", problem_2)
    print("\nчисла:")
    for key, value in result["numbers"].items():
        print("   %-26s %s" % (key, value))
    print("\n" + summary(result))
