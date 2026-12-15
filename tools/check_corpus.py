# -*- coding: utf-8 -*-
"""Проверка корпуса: состав, файлы, отсутствие похожих на ПДн последовательностей.

Запуск:  python tools\\check_corpus.py
Код возврата 0 — корпус в порядке; 1 — есть проблема.
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CORPUS = ROOT / "tests" / "corpus"

EXPECTED_COUNTS = {
    "pdf_text": 10, "scan": 8, "photo": 6, "qr": 3,
    "incomplete": 3, "damaged": 2, "wrong_type": 2,
}
TEXT_SUFFIXES = {".json", ".md", ".txt", ".csv"}

# Похожие на персональные данные последовательности. Это эвристика: она ищет
# телефоны, СНИЛС, паспортные данные и длинные номера квитанций, а не любые цифры.
PII_PATTERNS = [
    ("телефон", re.compile(r"(?<!\d)(?:\+7|8)[\s\-()]*\d{3}[\s\-()]*\d{3}[\s\-]*\d{2}[\s\-]*\d{2}(?!\d)")),
    ("СНИЛС", re.compile(r"(?<!\d)\d{3}[- ]\d{3}[- ]\d{3}[ -]?\d{2}(?!\d)")),
    ("паспорт", re.compile(r"(?i)паспорт[^\n]{0,50}\b\d{4}\s*\d{6}\b")),
    ("номер квитанции", re.compile(r"(?i)квитанц[^\n]{0,40}(?:№|номер)\s*\d{5,}")),
    ("e-mail", re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")),
]


def text_of(path):
    if path.suffix.lower() in TEXT_SUFFIXES:
        try:
            return path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            return ""
    if path.suffix.lower() == ".pdf":
        try:
            import pymupdf
            document = pymupdf.open(str(path))
            try:
                return "\n".join(page.get_text() or "" for page in document)
            finally:
                document.close()
        except Exception:      # noqa: BLE001
            return ""
    return ""


def find_pii(path):
    text = text_of(path)
    if not text:
        return []
    found = []
    for name, pattern in PII_PATTERNS:
        match = pattern.search(text)
        if match:
            found.append("%s: %s" % (name, match.group(0)[:60]))
    return found


def main():
    manifest_path = CORPUS / "manifest.json"
    if not manifest_path.exists():
        print("Нет manifest.json в", CORPUS)
        return 1
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    documents = manifest.get("documents") or []
    errors = []
    counts = {}
    for item in documents:
        category = item.get("category", "?")
        counts[category] = counts.get(category, 0) + 1
        file_path = CORPUS / item.get("file", "")
        if not file_path.is_file():
            errors.append("нет файла: %s" % file_path)
            continue
        gt_path = CORPUS / "ground_truth" / (item.get("doc_id", "") + ".json")
        if not gt_path.is_file():
            errors.append("нет разметки: %s" % gt_path)
        else:
            try:
                gt = json.loads(gt_path.read_text(encoding="utf-8"))
                for key in ("doc_id", "type", "pages", "fields", "codes", "notes"):
                    if key not in gt:
                        errors.append("в разметке %s нет ключа %s" % (gt_path.name, key))
            except Exception as problem:      # noqa: BLE001
                errors.append("разметка не читается: %s: %s" % (gt_path.name, problem))
    for category, expected in EXPECTED_COUNTS.items():
        if counts.get(category, 0) != expected:
            errors.append("категория %s: ожидалось %d, а есть %d"
                          % (category, expected, counts.get(category, 0)))
    # Похожие на ПДн последовательности ищем во всех текстовых и PDF-файлах корпуса.
    for path in CORPUS.rglob("*"):
        if not path.is_file():
            continue
        for finding in find_pii(path):
            errors.append("похоже на ПДн в %s — %s" % (path.relative_to(CORPUS), finding))

    print("Корпус:", CORPUS)
    print("Документов:", len(documents))
    for category in sorted(counts):
        print("  %-12s %d" % (category, counts[category]))
    if errors:
        print("\nПРОБЛЕМЫ:")
        for problem in errors[:40]:
            print("  -", problem)
        if len(errors) > 40:
            print("  ... ещё", len(errors) - 40)
        return 1
    print("\nКорпус в порядке: состав совпадает, похожих на ПДн последовательностей не найдено.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
