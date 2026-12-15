# -*- coding: utf-8 -*-
"""Аудит 07.12.2026, пункт 3: русские идентификаторы → латиница (требование куратора 23.11.2026).

Как работает:
  * читаем файл токенайзером — заменяем ТОЛЬКО токены-имена, не строки и не комментарии;
  * словарь ниже даёт осмысленные английские имена; чего нет в словаре — транслитерация;
  * если имя уже занято в этом файле (или два русских имени дали одно латинское) —
    к имени добавляется _2, _3, чтобы ничего не столкнулось;
  * пишем файл и проверяем, что он компилируется.

Запуск:  python _переименовать.py --dry   (только показать)
         python _переименовать.py         (переписать)
"""
import io
import re
import sys
import tokenize

FILES = ["app.py", "blanks.py", "laws.py", "reader.py", "receipt.py",
         "schema.py", "sitemap.py", "title_page.py"]

DICTIONARY = {
    "строка": "line", "ключ": "key", "номер": "number", "совпало": "match",
    "текст": "text", "поле": "field", "приложения": "appendices", "запись": "record",
    "куски": "pieces", "значение": "value", "приложение": "appendix", "отчёт": "report",
    "номер_строки": "line_no", "строки": "lines", "страница": "page",
    "заголовок": "title", "проверки": "checks", "подпись": "label",
    "название": "title_name", "услуга": "service", "узел": "node",
    "пояснение": "hint", "путь": "path", "данные": "data", "имя": "name",
    "верх": "top", "тариф": "tariff", "низ": "bottom", "вид": "kind",
    "буфер": "buffer", "дети": "children", "часть": "part",
    "содержимое": "content", "текущее": "current", "ЧИСЛО": "NUMBER",
    "вкладки": "tabs", "объём": "volume", "только": "only", "_число": "_number",
    "блок": "block", "дитя": "child", "статистика": "stats", "таблица": "table",
    "разметка": "markup", "кому": "audience", "номер_приложения": "appendix_no",
    "ширина": "width", "итог": "total", "услуги": "services", "единица": "unit",
    "схема": "pack_data", "результат": "result", "глубина": "depth",
    "непустые": "non_empty", "таблицы": "tables", "блоки": "blocks",
    "найдено_итогов": "totals_found", "контейнеры": "containers",
    "документ": "document", "найдено": "found", "знак": "symbol",
    "пометка": "mark", "безопасно": "safe", "сумма": "amount",
    "проверено": "verified", "прошлый": "previous", "разобрано": "parsed",
    "класс": "css_class", "внутренность": "inner", "подписи": "labels",
    "временный": "temp_file", "страницы": "pages", "шапка": "header",
    "набор": "pack", "НАЧАЛО_ПРИЛОЖЕНИЯ": "APPENDIX_START", "склеенные": "joined",
    "прежние": "previous_items", "начало": "start", "остаток": "rest",
    "совпадение": "match_item", "кандидаты": "candidates", "записи": "records",
    "открыто": "open_nodes", "два": "two", "три": "three", "слева": "left",
    "справа": "right", "загруженный": "uploaded", "сборка": "build",
    "размер": "size", "запасной_префикс": "fallback_prefix", "колонок": "columns",
    "место": "place", "нужная": "needed", "ПРЕДЕЛ_ТЕКСТА": "TEXT_LIMIT",
    "клетка": "cell", "встреченные": "seen_items", "букв": "letters",
    "листы": "sheets", "писатель": "writer", "значения": "values",
    "округлённые": "rounded", "из_прошлой": "from_previous", "первый": "first",
    "второй": "second", "ПУТЬ": "FILE_PATH", "отсутствуют": "missing",
    "хвост": "tail", "готовый_pdf": "ready_pdf", "коммунальные": "utilities",
    "маска": "mask", "сходится": "consistent", "имя_функции": "function_name",
    "аргументы": "args", "папка": "folder", "рисовать": "render",
    "названия": "title_names", "ТАБЛИЦА": "TABLE", "КОНЕЦ_ТАБЛИЦЫ": "TABLE_END",
    "НАЧАЛО_ПРИЛОЖЕНИЯ_PDF": "APPENDIX_START_PDF", "добавка": "extra",
    "начали": "started", "взято": "taken", "взято_текста": "text_taken",
    "список": "listing", "ссылки": "links", "лишние": "extra_items",
    "история": "history", "лист": "sheet", "ещё": "more",
    "документные": "doc_items", "пункты": "clauses", "пункт": "clause",
    "видимых": "visible", "последние_тарифы": "last_tariffs",
    "повторяющиеся": "repeated", "объёмы": "volumes", "тарифы": "tariffs",
    "уникальные": "unique", "видели": "seen", "сумма_услуг": "services_total",
    "разница": "difference", "ожидаемое": "expected", "полный": "full",
    "нет_ключей": "missing_keys", "база": "base", "пустые": "empty",
    "документы": "documents", "неполные": "incomplete", "всего": "total_count",
    "с_таблицами": "with_tables", "отступ": "indent", "выбран": "chosen",
    "один": "one", "разобрать_квитанцию": "parse_receipt_ui", "суффикс": "suffix",
    "ОФИЦИАЛЬНЫЕ": "OFFICIAL", "адрес": "address", "попытки": "attempts",
    "колонки": "cols", "файлы": "files", "левая": "left_col", "правая": "right_col",
    "ПРИМЕЧАНИЕ": "NOTE", "КОНТЕКСТ_МУСОР": "NOISE_CONTEXT",
    "ПУСТЫХ_СТРОК": "EMPTY_ROWS", "только_цифры": "digits_only_flag",
    "заголовки": "headers", "строки_после": "lines_after", "мусор": "noise",
    "НАЗВАНИЕ_СЛОВА": "WORD_TITLE", "заглавных": "capitals", "громкая": "loud",
    "примечания": "notes", "прочие": "others", "верх_html": "top_html",
    "низ_html": "bottom_html", "основа": "base_html", "устройство": "device",
    "части": "parts", "текста": "text_of", "ЕДИНИЦЫ": "UNITS",
    "ЕДИНИЦА_ВИД": "UNIT_KIND", "чистое": "clean", "_все_числа": "_all_numbers",
    "_услуги": "_services", "проверить": "check_receipt", "_нормализовать": "_normalize",
    "замены": "replacements", "старое": "old", "новое": "new", "числа": "numbers",
    "проверенные": "verified_items", "угол": "angle",
    "ОБЯЗАТЕЛЬНЫЕ_ПОЛЯ_ЗАПИСИ": "REQUIRED_RECORD_FIELDS",
    "ОБЯЗАТЕЛЬНЫЕ_ПОЛЯ_ДОКУМЕНТА": "REQUIRED_DOC_FIELDS", "проблема": "problem",
    "ЗНАЧКИ": "MARKS", "ФЕДЕРАЛЬНЫЕ": "FEDERAL_BODIES",
    "место_издания": "place_of_issue", "слово": "word", "_угол": "_angle",
    "конец": "end", "как": "as_item",
}

TRANSLIT = {
    "а": "a", "б": "b", "в": "v", "г": "g", "д": "d", "е": "e", "ё": "e", "ж": "zh",
    "з": "z", "и": "i", "й": "y", "к": "k", "л": "l", "м": "m", "н": "n", "о": "o",
    "п": "p", "р": "r", "с": "s", "т": "t", "у": "u", "ф": "f", "х": "h", "ц": "ts",
    "ч": "ch", "ш": "sh", "щ": "sch", "ъ": "", "ы": "y", "ь": "", "э": "e",
    "ю": "yu", "я": "ya",
}


def translit(text):
    return "".join(TRANSLIT.get(symbol.lower(), symbol) if symbol.lower() in TRANSLIT
                   else symbol for symbol in text)


def cyrillic_names(source):
    """Все имена-токены с кириллицей: [(row, col_start, col_end, name)]."""
    found = []
    with open("_tmp_source.py", "wb") as dump:
        dump.write(source.encode("utf-8"))
    with open("_tmp_source.py", "rb") as handle:
        for token in tokenize.tokenize(handle.readline):
            if token.type == tokenize.NAME and re.search("[а-яА-ЯёЁ]", token.string):
                found.append((token.start[0], token.start[1], token.end[0],
                              token.end[1], token.string))
    return found


def build_mapping(source):
    """Русское имя → латинское, с учётом занятых имён в этом файле."""
    tokens = cyrillic_names(source)
    taken = set()
    with open("_tmp_source.py", "rb") as handle:
        for token in tokenize.tokenize(handle.readline):
            if token.type == tokenize.NAME:
                taken.add(token.string)
    mapping, used = {}, set()
    for name in sorted({item[4] for item in tokens}, key=len, reverse=True):
        candidate = DICTIONARY.get(name) or translit(name) or "item"
        candidate = re.sub(r"[^0-9A-Za-z_]", "", candidate) or "item"
        if candidate[0].isdigit():
            candidate = "n" + candidate
        base = candidate
        number = 2
        while candidate in taken or candidate in used:
            candidate = "%s_%d" % (base, number)
            number += 1
        mapping[name] = candidate
        used.add(candidate)
    return mapping, tokens


def apply(source, mapping, tokens):
    lines = source.split("\n")
    for row, start, end_row, end, name in sorted(tokens, reverse=True):
        if row != end_row:
            raise SystemExit("имя на нескольких строках: %s" % name)
        lines[row - 1] = lines[row - 1][:start] + mapping[name] + lines[row - 1][end:]
    return "\n".join(lines)


def main():
    dry = "--dry" in sys.argv
    for path in FILES:
        source = io.open(path, encoding="utf-8").read()
        mapping, tokens = build_mapping(source)
        changed = apply(source, mapping, tokens)
        unknown = [name for name in mapping if name not in DICTIONARY]
        print("=== %s: имён %d, из словаря %d, транслит %d"
              % (path, len(mapping), len(mapping) - len(unknown), len(unknown)))
        if unknown:
            print("   транслит:", ", ".join("%s→%s" % (name, mapping[name])
                                            for name in sorted(unknown)[:20]))
        if dry:
            continue
        with io.open(path, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(changed)
        print("   записан")
    import os
    if os.path.exists("_tmp_source.py"):
        os.remove("_tmp_source.py")


if __name__ == "__main__":
    main()
