# -*- coding: utf-8 -*-
r"""RECOGNITION — текст с картинки или скана (English identifiers, 20.12.2026).

Русский текст остаётся только в сообщениях для человека; все имена — английские
(требование куратора). Работает на Тесеракте, локально, без интернета.

Почему свои повороты: телефон пишет снимок «как держали», и Тесеракт на перевёрнутой картинке
даёт мусор. Поэтому пробуем 0/90/180/270 и оставляем тот поворот, где больше настоящих слов
и цифр (замер 04.11.2026: 4 поворота против одного — разница в разы).

20.12.2026: локальный Tesseract 5.5.6 берётся из `.tools`, языковая модель — из
`tessdata_best`; включены `--oem 1`, `--psm 6`, `preserve_interword_spaces`, рендер до
300 dpi и чтение `conf` из TSV. Если локальной папки нет — прежний Tesseract и прежняя
деградация без него.
"""
import csv
import math
import os
import re
import subprocess
import sys
import tempfile
import time

import limits
import settings

try:
    import cv2
    import numpy as np
except ImportError:      # noqa: BLE001 — без OpenCV OCR работает по-старому
    cv2 = None
    np = None

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:      # noqa: BLE001
    pass

LOCAL_TESSERACT = os.path.join(settings.ROOT_DIR, ".tools", "tesseract-5.5.6", "tesseract.exe")
LOCAL_TESSDATA = os.path.join(settings.ROOT_DIR, ".tools", "tesseract-5.5.6", "tessdata_best")
TESSERACT_CANDIDATES = (
    LOCAL_TESSERACT,
    r"C:\Program Files\Tesseract-OCR\tesseract.exe",
    "tesseract",
)
LANGUAGES = "rus+eng"
TARGET_PIXELS = limits.TARGET_PIXELS
ROTATIONS = (0, 90, 180, 270)
DEFAULT_PSM = "6"
TABLE_PSM = "6"
FIELD_PSM = "7"
DIGIT_WHITELIST = "0123456789"
LOW_CONFIDENCE = 60.0
DESKEW_MIN_DEGREES = 3.0


def tesseract_path():
    """Где лежит Тесеракт: окружение → локальная папка → обычные варианты."""
    env_path = os.environ.get("TESSERACT_PATH")
    candidates = ((env_path,) if env_path else ()) + TESSERACT_CANDIDATES
    for candidate in candidates:
        if candidate and os.path.exists(candidate):
            return candidate
    return None


def tessdata_dir():
    """Лучшая русская модель, если она положена в отдельную папку проекта."""
    candidates = (os.environ.get("TESSDATA_DIR"), LOCAL_TESSDATA)
    required = ("rus.traineddata", "eng.traineddata")
    for candidate in candidates:
        if candidate and all(os.path.isfile(os.path.join(candidate, name))
                             for name in required):
            return candidate
    return None


def tesseract_version():
    """Версия найденного Тесеракта или None."""
    binary = tesseract_path()
    if not binary:
        return None
    try:
        result = subprocess.run([binary, "--version"], capture_output=True, text=True,
                                timeout=30)
    except (OSError, subprocess.SubprocessError):
        return None
    lines = (result.stdout or result.stderr or "").splitlines()
    return lines[0].strip() if lines else None


def has_tesseract():
    return tesseract_path() is not None


def quality(text):
    """Чем больше настоящих слов и цифр — тем правдоподобнее поворот.

    Слова считаем и латинские: наклейки и шильдики часто подписаны по-английски
    (S/N, MAC, Made in…), и без них поворот выбирался по одним цифрам.
    """
    words = len(re.findall(r"\b[а-яёa-z]{3,}\b", (text or "").lower()))
    digits = sum(1 for symbol in (text or "") if symbol.isdigit())
    return words * 2 + digits


def _tsv_confidence(path):
    """Средняя и минимальная уверенность слов из TSV; None — если слов нет."""
    if not os.path.exists(path):
        return None, None, 0
    values = []
    try:
        with open(path, encoding="utf-8", errors="replace", newline="") as handle:
            for row in csv.DictReader(handle, delimiter="\t"):
                if row.get("level") != "5" or not (row.get("text") or "").strip():
                    continue
                try:
                    confidence = float(row.get("conf", ""))
                except (TypeError, ValueError):
                    continue
                if confidence >= 0:
                    values.append(confidence)
    except OSError:
        return None, None, 0
    if not values:
        return None, None, 0
    return sum(values) / len(values), min(values), sum(
        1 for value in values if value < LOW_CONFIDENCE)


def _skew_angle(gray):
    """Небольшой наклон текста по длинным линиям; 0 — если линий не нашли."""
    if cv2 is None or np is None:
        return 0.0
    scale = min(1.0, 1200.0 / max(gray.shape))
    small = cv2.resize(gray, (0, 0), fx=scale, fy=scale)
    edges = cv2.Canny(small, 50, 150)
    lines = cv2.HoughLinesP(edges, 1, np.pi / 180, threshold=100,
                            minLineLength=small.shape[1] // 4, maxLineGap=20)
    if lines is None:
        return 0.0
    angles = []
    for x1, y1, x2, y2 in lines.reshape(-1, 4).astype(float):
        angle = math.degrees(math.atan2(y2 - y1, x2 - x1))
        if abs(angle) <= 10:
            angles.append(angle)
    return float(np.median(angles)) if angles else 0.0


def _preprocess_image(image_path, output_path):
    """Апскейл уже сделан рендером; здесь — наклон, бинаризация и линии таблиц.

    Возвращает путь к подготовленной картинке или None: тогда OCR идёт по исходной.
    """
    if cv2 is None or np is None:
        return None
    gray = cv2.imread(image_path, cv2.IMREAD_GRAYSCALE)
    if gray is None:
        return None
    height, width = gray.shape
    angle = _skew_angle(gray)
    if abs(angle) >= DESKEW_MIN_DEGREES:
        matrix = cv2.getRotationMatrix2D((width / 2, height / 2), angle, 1.0)
        gray = cv2.warpAffine(gray, matrix, (width, height), borderValue=255)
    blurred = cv2.GaussianBlur(gray, (3, 3), 0)
    binary = cv2.adaptiveThreshold(blurred, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
                                   cv2.THRESH_BINARY, 51, 10)
    inverted = 255 - binary
    horizontal = cv2.getStructuringElement(cv2.MORPH_RECT,
                                           (max(40, width // 20), 1))
    vertical = cv2.getStructuringElement(cv2.MORPH_RECT,
                                         (1, max(40, height // 20)))
    lines = cv2.bitwise_or(
        cv2.morphologyEx(inverted, cv2.MORPH_OPEN, horizontal),
        cv2.morphologyEx(inverted, cv2.MORPH_OPEN, vertical))
    clean = cv2.bitwise_and(binary, cv2.bitwise_not(lines))
    return output_path if cv2.imwrite(output_path, clean) else None


def _tesseract_args(binary, image_path, base_path, mode, digits_only=False):
    args = [
        binary, image_path, base_path,
        "-l", LANGUAGES,
        "--oem", "1",
        "--psm", str(mode or DEFAULT_PSM),
        "-c", "preserve_interword_spaces=1",
        "-c", "tessedit_create_tsv=1",
        "-c", "tessedit_create_txt=1",
    ]
    data_dir = tessdata_dir()
    if data_dir:
        args += ["--tessdata-dir", data_dir]
    if digits_only:
        args += ["-c", "tessedit_char_whitelist=" + DIGIT_WHITELIST]
    return args


def _run_tesseract(binary, image_path, base_path, mode, digits_only, timeout):
    """Один запуск Тесеракта: текст и уверенность из TSV."""
    try:
        subprocess.run(_tesseract_args(binary, image_path, base_path, mode, digits_only),
                       check=False, timeout=timeout,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError):
        return None
    result_path = base_path + ".txt"
    if not os.path.exists(result_path):
        return None
    with open(result_path, encoding="utf-8", errors="replace") as handle:
        text = handle.read().strip()
    confidence, minimum, low_words = _tsv_confidence(base_path + ".tsv")
    return {
        "text": text,
        "confidence": confidence,
        "min_confidence": minimum,
        "low_confidence": bool(minimum is not None and minimum < LOW_CONFIDENCE),
        "low_words": low_words,
        "preprocessed": False,
    }


def _ocr_detail(path, page, pixels, mode, angle,
                timeout=limits.OCR_TIMEOUT_SECONDS, digits_only=False):
    """Одна страница в одном повороте: текст, уверенность и откат на подготовку."""
    import pymupdf

    empty = {"text": "", "confidence": None, "min_confidence": None,
             "low_confidence": False, "low_words": 0, "preprocessed": False}
    binary = tesseract_path()
    if not binary:
        return empty
    work_dir = tempfile.mkdtemp(prefix="ocr_", dir=settings.temp_dir())
    image_path = os.path.join(work_dir, "page.png")
    base_path = os.path.join(work_dir, "text")
    try:
        document = pymupdf.open(path)
        try:
            sheet = document[page - 1]
            longest = max(sheet.rect.width, sheet.rect.height) or 1
            factor = limits.render_factor(longest, pixels)
            matrix = pymupdf.Matrix(factor, factor)
            if angle:
                matrix = matrix.prerotate(angle)
            sheet.get_pixmap(matrix=matrix).save(image_path)
        finally:
            document.close()
        first = _run_tesseract(binary, image_path, base_path, mode, digits_only, timeout)
        if first is None:
            return empty
        if digits_only:
            return first
        mean = first["confidence"]
        if first["text"] and (mean is None or mean >= LOW_CONFIDENCE):
            return first
        prepared_path = os.path.join(work_dir, "prepared.png")
        prepared = _preprocess_image(image_path, prepared_path)
        if not prepared:
            return first
        second = _run_tesseract(binary, prepared, base_path + "_prepared", mode,
                                digits_only, timeout)
        if second is None:
            return first
        second["preprocessed"] = True
        if not first["text"]:
            return second
        if quality(second["text"]) > quality(first["text"]):
            return second
        if quality(second["text"]) == quality(first["text"]):
            if (second["confidence"] or 0) > (first["confidence"] or 0):
                return second
        return first
    except Exception:      # noqa: BLE001 — распознавание не должно ронять разбор
        return empty
    finally:
        for name in os.listdir(work_dir):
            try:
                os.remove(os.path.join(work_dir, name))
            except OSError:
                pass
        try:
            os.rmdir(work_dir)
        except OSError:
            pass


def _ocr_once(path, page, pixels, mode, angle, timeout=limits.OCR_TIMEOUT_SECONDS):
    """Одна страница (или картинка) в одном повороте. Пустая строка — если не вышло."""
    return _ocr_detail(path, page, pixels, mode, angle, timeout=timeout)["text"]


def _osd_rotation(path, page):
    """Подсказка ориентации Тесеракта; None — если он не смог её определить."""
    import pymupdf

    binary = tesseract_path()
    if not binary or limits.OCR_TIMEOUT_SECONDS <= 0:
        return None
    work_dir = tempfile.mkdtemp(prefix="osd_", dir=settings.temp_dir())
    image_path = os.path.join(work_dir, "page.png")
    try:
        document = pymupdf.open(path)
        try:
            sheet = document[page - 1]
            longest = max(sheet.rect.width, sheet.rect.height) or 1
            factor = limits.render_factor(longest, 1200)
            sheet.get_pixmap(matrix=pymupdf.Matrix(factor, factor)).save(image_path)
        finally:
            document.close()
        result = subprocess.run([binary, image_path, "-", "--psm", "0"],
                                capture_output=True, text=True,
                                timeout=min(30, limits.OCR_TIMEOUT_SECONDS))
        match = re.search(r"Rotate:\s*(\d+)", result.stdout or "")
        return int(match.group(1)) if match else None
    except Exception:      # noqa: BLE001 — ориентация не должна ронять разбор
        return None
    finally:
        for name in os.listdir(work_dir):
            try:
                os.remove(os.path.join(work_dir, name))
            except OSError:
                pass
        try:
            os.rmdir(work_dir)
        except OSError:
            pass


def _best_detail(path, page, pixels, mode):
    """Лучший поворот с быстрым путём для заведомо прямого скана."""
    empty = {"text": "", "angle": 0, "confidence": None, "min_confidence": None,
             "low_confidence": False, "low_words": 0, "preprocessed": False}
    if limits.OCR_TIMEOUT_SECONDS <= 0:
        return empty
    deadline = time.monotonic() + limits.OCR_TIMEOUT_SECONDS
    best = empty
    best_score = -1
    angles = ROTATIONS
    rotation = _osd_rotation(path, page)
    if rotation in (0, 180):
        remaining = deadline - time.monotonic()
        if remaining > 0:
            detail = _ocr_detail(path, page, pixels, mode, rotation, timeout=remaining)
            if detail["text"]:
                return {**detail, "angle": rotation}
            best = {**detail, "angle": rotation}
            best_score = quality(detail["text"])
        angles = tuple(angle for angle in ROTATIONS if angle != rotation)
    for angle in angles:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            break
        detail = _ocr_detail(path, page, pixels, mode, angle, timeout=remaining)
        if (detail["preprocessed"] and detail["text"]
                and (detail["confidence"] or 0) >= 80):
            return {**detail, "angle": angle}
        score = quality(detail["text"])
        if score > best_score:
            best = {**detail, "angle": angle}
            best_score = score
    return best


def read_page(path, page=1, pixels=TARGET_PIXELS, mode=DEFAULT_PSM):
    """Текст одной страницы без поворотов."""
    return _ocr_once(path, page, pixels, mode, 0)


def read_page_best(path, page=1, pixels=TARGET_PIXELS, mode=DEFAULT_PSM):
    """Текст страницы с выбором лучшего поворота. Возвращает (text, angle)."""
    detail = _best_detail(path, page, pixels, mode)
    return detail["text"], detail["angle"]


def read_page_best_detail(path, page=1, pixels=TARGET_PIXELS, mode=DEFAULT_PSM):
    """Лучший поворот плюс уверенность слов и признак «нужна проверка»."""
    return _best_detail(path, page, pixels, mode)


def read_digits(path, page=1, mode=FIELD_PSM):
    """Цифры с выреза: вспомогательный режим, не основной путь распознавания."""
    return _ocr_detail(path, page, TARGET_PIXELS, mode, 0,
                       digits_only=True)["text"]


def orientation_angle_image(payload):
    """Угол текста по байтам картинки. Временный файл удаляется сразу."""
    handle, path = tempfile.mkstemp(suffix=".png", dir=settings.temp_dir())
    try:
        with os.fdopen(handle, "wb") as stream:
            stream.write(payload)
        return orientation_angle(path)
    except Exception:      # noqa: BLE001 — ориентация не должна ронять показ
        return 0
    finally:
        try:
            os.unlink(path)
        except OSError:
            pass


def orientation_angle(png_path):
    """Насколько текст повёрнут: 0, 90, 180 или 270 (проверка ориентации Тесеракта)."""
    binary = tesseract_path()
    if not binary:
        return 0
    try:
        result = subprocess.run([binary, png_path, "-", "--psm", "0"],
                                capture_output=True, text=True, timeout=90)
        match = re.search(r"Rotate:\s*(\d+)", result.stdout or "")
        return int(match.group(1)) if match else 0
    except Exception:      # noqa: BLE001
        return 0


def page_count(path):
    """Сколько страниц в PDF (0 — если файл не PDF)."""
    try:
        import pymupdf
        document = pymupdf.open(path)
        try:
            return len(document)
        finally:
            document.close()
    except Exception:      # noqa: BLE001
        return 0


if __name__ == "__main__":
    if len(sys.argv) > 1:
        text, angle = read_page_best(sys.argv[1], 1)
        print("поворот: %s · знаков: %d · цифр: %d"
              % (angle, len(text), sum(1 for symbol in text if symbol.isdigit())))
        print(text[:400])
    else:
        print("Тесеракт:", tesseract_path() or "НЕ НАЙДЕН")
        print("Версия:", tesseract_version() or "не прочитана")
        print("Модели:", tessdata_dir() or "стандартные")
        print("Запуск: python recognition.py \"путь\\к\\скану.pdf\"")
