# -*- coding: utf-8 -*-
r"""TABLE_GRID — таблица на изображении: сетка, клетки, текст (08.12.2026).

Зачем: структуру таблиц сейчас даёт только текстовый слой PDF и маркеры
`[таблица]`. Фотография бланка или журнала (снято на телефон, скан) структуры
не даёт — этот модуль находит сетку по линиям и читает каждую клетку.

Конвейер:
  1. рабочее уменьшение: длинная сторона до ~2000 px (скорость);
  2. серое изображение + adaptiveThreshold (линии — белое на чёрном);
  3. морфология: горизонтальные и вертикальные линии (getStructuringElement);
  4. пересечения линий → координаты → строки и столбцы сетки;
  5. нарезка клеток, проверка «есть ли чернила», OCR каждой клетки (Tesseract);
  6. результат: {"rows", "cols", "cells": [[...]]} — пустые клетки остаются
     пустыми строками, чтобы колонки не съезжали.

Фолбэк: линий меньше порога (рукопись, фото без рамок, кривая съёмка) — модуль
возвращает None, и приложение работает как раньше. Порог: меньше 3 линий по
любой оси (значит, меньше 2 строк или 2 столбцов) — «не таблица».

Ограничения (записаны в отчёт):
  * таблица без линий (только пробелы) не распознаётся — нужен другой подход;
  * рукописный текст читается плохо: Tesseract обучен на печатном;
  * косой снимок и блики ломают линии — сетка может не восстановиться.
"""
import os
import subprocess
import sys
import tempfile

import cv2
import numpy as np

import recognition
import settings

MAX_SIDE = 2000          # длинная сторона рабочей копии, px
MIN_LINES = 3            # меньше трёх линий по любой оси — не таблица (нужно ≥ 2 строк)
INK_SHARE = 0.008        # доля тёмных точек в клетке; ниже — клетка считается пустой
PADDING = 4              # отступ от линии при нарезке, px
MAX_CELLS = 400          # предохранитель: «сетка» на весь лист — это не таблица
OCR_TIMEOUT = 20         # секунд на одну клетку

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:      # noqa: BLE001
    pass


def load_image(path, max_side=MAX_SIDE):
    """Картинка в память, длинная сторона не больше max_side. None — если не читается.

    Читаем байты через numpy, а не cv2.imread напрямую: OpenCV на Windows не открывает
    путь с кириллицей («Снимок экрана …png») и молча возвращает None.
    """
    try:
        payload = np.fromfile(str(path), dtype=np.uint8)
    except (OSError, ValueError):
        return None
    if payload.size == 0:
        return None
    image = cv2.imdecode(payload, cv2.IMREAD_COLOR)
    if image is None:
        return None
    height, width = image.shape[:2]
    longest = max(height, width)
    if longest > max_side:
        factor = max_side / float(longest)
        image = cv2.resize(image, None, fx=factor, fy=factor, interpolation=cv2.INTER_AREA)
    return image


def binarize(gray):
    """Чёрно-белая картина: линии и текст — белое, фон — чёрное."""
    return cv2.adaptiveThreshold(gray, 255, cv2.ADAPTIVE_THRESH_MEAN_C,
                                 cv2.THRESH_BINARY_INV, 25, 10)


def line_mask(binary, kind):
    """Маска только горизонтальных (kind='h') или только вертикальных линий."""
    height, width = binary.shape[:2]
    if kind == "h":
        length = max(15, width // 25)
        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (length, 1))
    else:
        length = max(15, height // 25)
        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (1, length))
    return cv2.morphologyEx(binary, cv2.MORPH_OPEN, kernel, iterations=1)


def line_positions(mask, axis, share=0.35):
    """Где проходят линии: центры групп подряд идущих строк (axis=1) или столбцов (axis=0)."""
    profile = mask.sum(axis=axis) / 255.0
    length = mask.shape[1] if axis == 1 else mask.shape[0]
    indexes = np.where(profile >= length * share)[0]
    groups = []
    for index in indexes:
        if groups and index - groups[-1][-1] <= 3:
            groups[-1].append(int(index))
        else:
            groups.append([int(index)])
    return [int(round(sum(group) / float(len(group)))) for group in groups]


def _ocr_cell(cell, work_dir, number):
    """Текст одной клетки. Пустая строка — если не прочиталось."""
    binary = recognition.tesseract_path()
    if binary is None:
        return ""
    height = cell.shape[0]
    if height < 28:                       # мелкий текст Tesseract читает плохо — увеличиваем
        factor = 28.0 / max(1, height)
        cell = cv2.resize(cell, None, fx=factor, fy=factor, interpolation=cv2.INTER_CUBIC)
    cell = cv2.copyMakeBorder(cell, 8, 8, 8, 8, cv2.BORDER_CONSTANT, value=255)
    image_path = os.path.join(work_dir, "cell_%03d.png" % number)
    base_path = image_path[:-4]
    if not cv2.imwrite(image_path, cell):
        return ""
    try:
        subprocess.run([binary, image_path, base_path, "-l", recognition.LANGUAGES,
                        "--psm", "7"], check=False, timeout=OCR_TIMEOUT,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception:      # noqa: BLE001 — не прочиталось, клетка останется пустой
        return ""
    result_path = base_path + ".txt"
    if not os.path.exists(result_path):
        return ""
    try:
        with open(result_path, encoding="utf-8", errors="replace") as handle:
            text = handle.read()
    finally:
        for name in (image_path, result_path):
            try:
                os.remove(name)
            except OSError:
                pass
    return " ".join(text.split())


def find_table(path, max_cells=MAX_CELLS):
    """Найти таблицу на изображении.

    Возвращает {"rows", "cols", "cells", "path"} или None, если сетки нет.
    """
    image = load_image(path)
    if image is None:
        return None
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    binary = binarize(gray)
    horizontal = line_mask(binary, "h")
    vertical = line_mask(binary, "v")
    rows = line_positions(horizontal, axis=1)
    columns = line_positions(vertical, axis=0)
    if len(rows) < MIN_LINES or len(columns) < MIN_LINES:
        return None
    row_count = len(rows) - 1
    column_count = len(columns) - 1
    if row_count < 2 or column_count < 2:
        return None
    if row_count * column_count > max_cells:
        return None
    cells = []
    work_dir = tempfile.mkdtemp(prefix="grid_", dir=settings.temp_dir())
    number = 0
    try:
        for row in range(row_count):
            line = []
            top, bottom = rows[row] + PADDING, rows[row + 1] - PADDING
            for column in range(column_count):
                left, right = columns[column] + PADDING, columns[column + 1] - PADDING
                if bottom <= top or right <= left:
                    line.append("")
                    continue
                patch = gray[top:bottom, left:right]
                ink = float(np.count_nonzero(binary[top:bottom, left:right])) / max(1, patch.size)
                if ink < INK_SHARE:
                    line.append("")
                    continue
                number += 1
                line.append(_ocr_cell(patch, work_dir, number))
            cells.append(line)
    finally:
        try:
            for name in os.listdir(work_dir):
                os.remove(os.path.join(work_dir, name))
            os.rmdir(work_dir)
        except OSError:
            pass
    return {"rows": row_count, "cols": column_count, "cells": cells, "path": str(path)}


def as_csv(table, delimiter=";"):
    """Таблица → CSV-текст с меткой BOM: Excel откроет без пляски с кодировками."""
    lines = []
    for row in table.get("cells") or []:
        parts = []
        for cell in row:
            text = str(cell or "").replace('"', '""')
            parts.append('"%s"' % text)
        lines.append(delimiter.join(parts))
    return "\ufeff" + "\r\n".join(lines)


# --------------------------------------------------------------------------------------- проверка
SAMPLE = [
    ["Услуга", "Объём", "Сумма"],
    ["Вода", "2,5", "112,50"],
    ["Тепло", "1,2", "340,00"],
]


def make_sample(path, rows=3, columns=3, cell_width=220, cell_height=90, font_name="arial.ttf",
                line_width=3, title="Самопроверка таблицы"):
    """Нарисовать таблицу программно (PIL): сетка + текст. Возвращает список значений."""
    from PIL import Image, ImageDraw, ImageFont

    width = columns * cell_width
    height = rows * cell_height
    image = Image.new("RGB", (width, height), "white")
    draw = ImageDraw.Draw(image)
    font_path = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts", font_name)
    try:
        font = ImageFont.truetype(font_path, size=int(cell_height * 0.42))
    except Exception:      # noqa: BLE001 — шрифта нет: берём встроенный
        font = ImageFont.load_default()
    for index in range(rows + 1):
        draw.line([(0, index * cell_height), (width, index * cell_height)],
                  fill="black", width=line_width)
    for index in range(columns + 1):
        draw.line([(index * cell_width, 0), (index * cell_width, height)],
                  fill="black", width=line_width)
    values = []
    for row in range(rows):
        line = []
        for column in range(columns):
            text = ""
            if row < len(SAMPLE) and column < len(SAMPLE[row]):
                text = SAMPLE[row][column]
            line.append(text)
            if text:
                box = draw.textbbox((0, 0), text, font=font)
                x = column * cell_width + (cell_width - (box[2] - box[0])) / 2
                y = row * cell_height + (cell_height - (box[3] - box[1])) / 2 - box[1] / 2
                draw.text((x, y), text, fill="black", font=font)
        values.append(line)
    image.save(path)
    return values


def normalize(text):
    """Один вид для сравнения: без регистра, пробелов и типографских отличий."""
    value = str(text or "").lower().replace("ё", "е")
    for source in (",", ":", ";"):
        value = value.replace(source, ".")
    return "".join(symbol for symbol in value if symbol.isalnum() or symbol == ".")


def compare(recognized, expected, threshold=0.7):
    """Сколько клеток совпало. Цифры сверяются строго, слова — с допуском 30 %."""
    import difflib

    matched = 0
    details = []
    for row, expected_row in enumerate(expected):
        for column, expected_cell in enumerate(expected_row):
            got = ""
            if row < len(recognized) and column < len(recognized[row]):
                got = recognized[row][column]
            if not expected_cell:
                matched += 1
                continue
            left, right = normalize(got), normalize(expected_cell)
            if left == right:
                matched += 1
            elif any(symbol.isdigit() for symbol in expected_cell):
                details.append("цифры: ждали %r, получили %r" % (expected_cell, got))
            elif difflib.SequenceMatcher(None, left, right).ratio() >= threshold:
                matched += 1
            else:
                details.append("слово: ждали %r, получили %r" % (expected_cell, got))
    return matched, details


if __name__ == "__main__":
    folder = tempfile.mkdtemp(prefix="grid_test_", dir=settings.temp_dir())
    sample_path = os.path.join(folder, "sample.png")
    expected = make_sample(sample_path)
    print("тестовая таблица: %d × %d, файл %s" % (len(expected), len(expected[0]), sample_path))
    result = find_table(sample_path)
    if result is None:
        print("ПРОВАЛ: сетка не найдена")
        raise SystemExit(1)
    print("найдено: %d строк × %d столбцов" % (result["rows"], result["cols"]))
    for line in result["cells"]:
        print("   | %s |" % " | ".join(cell or "·" for cell in line))
    matched, details = compare(result["cells"], expected)
    total = sum(1 for line in expected for cell in line if cell)
    print("совпало клеток: %d из %d" % (matched, total))
    for detail in details:
        print("   ", detail)

    big_path = os.path.join(folder, "big.png")
    make_sample(big_path, rows=10, columns=6, cell_width=666, cell_height=300)
    import time
    started = time.perf_counter()
    big = find_table(big_path)
    elapsed = time.perf_counter() - started
    print("\nбольшое фото 4000×3000: %s, время %.2f с"
          % (("%d × %d" % (big["rows"], big["cols"])) if big else "не найдено", elapsed))

    ok = matched >= total * 0.8 and big is not None and elapsed <= 10.0
    print("\nИТОГ:", "ок" if ok else "ПРОВАЛ")
    for name in os.listdir(folder):
        try:
            os.remove(os.path.join(folder, name))
        except OSError:
            pass
    try:
        os.rmdir(folder)
    except OSError:
        pass
    raise SystemExit(0 if ok else 1)
