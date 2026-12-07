# -*- coding: utf-8 -*-
r"""CHECK_BASE — сверка цитат базы знаний с официальными текстами (25.11.2026).

Зачем: база хранит фрагменты законов «дословно». Любая правка при копировании —
преднамеренная или случайная — делает цитату недостоверной. Поэтому цитаты не «на глаз»,
а машинной сверкой с официальными текстами из `data/laws`.

Правило сверки:
  * приводим оба текста к одному виду (ё→е, тире и кавычки простые, «№»→«N», пробелы);
  * ищем цитату в официальном тексте целиком;
  * нашлась — «совпадает дословно»; не нашлась — показываем, где именно расходятся буквы.

Итог: {"total", "exact", "mismatches": [{...}]}. Приложение показывает его на экране,
скрипт `_проверить_сверку.py` пишет тот же итог в отчёт.
"""
import json
import os
import re

import laws

MODULE_DIR = os.path.dirname(os.path.abspath(__file__))
BASE_PATH = os.path.join(MODULE_DIR, "data", "knowledge_base.json")

TYPOGRAPHY = {
    "ё": "е", "Ё": "Е",
    "—": "-", "–": "-", "―": "-", "−": "-",
    "«": '"', "»": '"', "“": '"', "”": '"', "„": '"',
    "’": "'", "‘": "'", "…": "...",
    "\u00a0": " ", "\u2009": " ", "\u202f": " ", "\ufeff": "",
}


def normalize(text, numbers=True):
    """Один вид для сравнения: без типографских отличий и лишних пробелов."""
    for source_symbol, target_symbol in TYPOGRAPHY.items():
        text = text.replace(source_symbol, target_symbol)
    if numbers:
        text = text.replace("№", "N")
    text = re.sub(r"\*+", "", text)
    # градусы: «+18 °C», «+18°С» и «+18°» — одно и то же
    text = re.sub(r"\s*°\s*[cCсС]?", "°", text)
    # таблицы в официальных текстах идут ячейками: «|» между колонками считаем пробелом,
    # иначе одна и та же фраза выглядит по-разному в базе и в законе
    text = text.replace("|", " ")
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def official_text(entry):
    """Официальный текст закона целиком — из комплекта программы."""
    if entry["kind"] == "pdf":
        try:
            import pymupdf                    # noqa: PLC0415

            document = pymupdf.open(laws.path_of(entry))
            try:
                pieces = [sheet.get_text() or "" for sheet in document]
            finally:
                document.close()
            return "\n".join(pieces)
        except Exception:      # noqa: BLE001
            return ""
    return "\n".join(laws.text_lines(entry))


def load_records(path=BASE_PATH):
    """Записи базы знаний."""
    with open(path, encoding="utf-8") as handle:
        return json.load(handle).get("records", [])


def verify(path=BASE_PATH):
    """Сверить все цитаты. Возвращает итог и подробности по расхождениям."""
    records = load_records(path)
    catalog = {entry["label"]: entry for entry in laws.CATALOG}
    texts = {}
    result = {"total": len(records), "exact": 0, "mismatches": []}
    for number, record in enumerate(records, 1):
        label = record.get("document", "")
        entry = catalog.get(label)
        if entry is None:
            result["mismatches"].append({"number": number, "document": label,
                                          "clause": record.get("clause", ""),
                                          "reason": "закона нет в комплекте",
                                          "similarity": 0.0})
            continue
        if label not in texts:
            texts[label] = normalize(official_text(entry))
        quote = normalize(record.get("text", ""))
        if quote and quote in texts[label]:
            result["exact"] += 1
            continue
        import difflib                        # noqa: PLC0415

        window = max(len(quote), 40)
        best = 0.0
        best_piece = ""
        # Шаг 1/12 длины окна: при шаге window//3 лучшее совпадение могло оказаться
        # между двумя окнами, и диагностика показывала не тот кусок закона.
        step = max(1, window // 12)
        for start in range(0, max(1, len(texts[label]) - window + 1), step):
            piece = texts[label][start:start + window]
            ratio = difflib.SequenceMatcher(None, quote, piece).quick_ratio()
            if ratio > best:
                best, best_piece = ratio, piece
        exact_ratio = difflib.SequenceMatcher(None, quote, best_piece).ratio()
        result["mismatches"].append({"number": number, "document": label,
                                      "clause": record.get("clause", ""),
                                      "reason": "цитата не найдена дословно",
                                      "similarity": round(exact_ratio, 3),
                                      "in_base": record.get("text", "")[:300],
                                      "in_law": best_piece[:300]})
    return result


def summary(result):
    """Короткая строка для экрана."""
    if not result["total"]:
        return "База пуста — сверять нечего."
    if result["exact"] == result["total"]:
        return "Все %d цитат совпадают с официальными текстами дословно." % result["total"]
    return ("Совпадает дословно %d из %d цитат. Требуют внимания: %d."
            % (result["exact"], result["total"], len(result["mismatches"])))


if __name__ == "__main__":
    import sys                               # noqa: PLC0415

    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:      # noqa: BLE001
        pass
    report = verify()
    print(summary(report))
    for item in report["mismatches"]:
        print("- №%d %s · %s · сходство %.3f"
              % (item["number"], item["document"][:50], item["clause"],
                 item.get("similarity", 0)))
        print("   в базе:  %s" % item.get("in_base", "")[:160])
        print("   в законе:%s" % item.get("in_law", "")[:160])
