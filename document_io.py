# -*- coding: utf-8 -*-
"""Чтение загруженного документа: тип по сигнатуре, лимиты, временный файл."""
import os
import tempfile
import time

import limits
import logging_utils
import recognition
import settings

LOGGER = logging_utils.get_logger("document")

# Временная папка документа живёт до drop_temp: так путь можно показать, а потом
# удалить и файл, и папку. Ошибка удаления не роняет приложение.
_TEMP_DIRS = {}


class DocumentError(Exception):
    """Понятная ошибка чтения документа: код, текст для человека и совет."""

    def __init__(self, code, message, advice=""):
        super().__init__(message)
        self.code = code
        self.message = message
        self.advice = advice

    def user_text(self):
        if self.advice:
            return self.message + "\n\nЧто делать: " + self.advice
        return self.message


def detect_format(data):
    """Какой это файл — по первым байтам, а не по расширению."""
    if not data:
        return None
    if data.startswith(b"%PDF-"):
        return "pdf"
    if data.startswith(b"\xff\xd8\xff"):
        return "jpeg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if data[:4] in (b"II*\x00", b"MM\x00*"):
        return "tiff"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp"
    return None


def _suffix(kind):
    return "." + ("jpg" if kind == "jpeg" else kind)


def drop_temp(path):
    """Удалить временный файл и его папку; ошибка удаления не роняет приложение."""
    try:
        if path and os.path.exists(path):
            os.unlink(path)
    except OSError:
        pass
    holder = _TEMP_DIRS.pop(path, None)
    if holder is not None:
        try:
            holder.cleanup()
        except OSError:
            pass


def _elapsed_ms(started):
    return int((time.monotonic() - started) * 1000)


def read_document(uploaded):
    """Прочитать загруженный файл: (pages, document_name, needs_ocr, temp_path)."""
    started = time.monotonic()
    size, kind = 0, "unknown"
    try:
        name = getattr(uploaded, "name", "")
        data = uploaded.getvalue()
        size = len(data)
        if not data:
            raise DocumentError("empty_file", "Файл пустой.",
                                "Загрузите документ с содержимым.")
        limit_mb = settings.max_upload_mb()
        if size > limit_mb * 1024 * 1024:
            raise DocumentError(
                "too_large",
                "Файл больше допустимого размера (%d МБ)." % limit_mb,
                "Уменьшите файл или разделите его на части.")
        kind = detect_format(data)
        if kind is None:
            raise DocumentError(
                "unsupported_type",
                "Файл не похож на PDF или картинку (JPG, PNG, TIFF, WEBP).",
                "Проверьте тип файла и загрузите PDF или снимок документа.")

        temp_dir = tempfile.TemporaryDirectory(prefix="neuro_", dir=settings.temp_dir())
        path = os.path.join(temp_dir.name, "document" + _suffix(kind))
        _TEMP_DIRS[path] = temp_dir
        try:
            with open(path, "wb") as file_handle:
                file_handle.write(data)

            pages, needs_ocr = [], False
            if kind == "pdf":
                import pymupdf                   # noqa: PLC0415

                try:
                    document = pymupdf.open(path)
                except Exception as problem:     # noqa: BLE001
                    raise DocumentError(
                        "broken_file",
                        "Не удалось открыть PDF: файл повреждён или обрезан.",
                        "Загрузите другой файл или PDF с текстовым слоем.") from problem
                try:
                    count = len(document)
                    if count == 0:
                        raise DocumentError("empty_pdf", "В PDF нет страниц.",
                                            "Загрузите документ со страницами.")
                    if count > limits.MAX_PAGES:
                        raise DocumentError(
                            "too_many_pages",
                            "В документе %d страниц, а можно не больше %d." % (count, limits.MAX_PAGES),
                            "Разделите файл на части до %d страниц." % limits.MAX_PAGES)
                    for number, sheet in enumerate(document, 1):
                        pages.append({"page": number, "text": (sheet.get_text() or "").strip()})
                finally:
                    document.close()
                needs_ocr = sum(len(page["text"]) for page in pages) < 40
            else:
                pages, needs_ocr = [], True

            if needs_ocr:
                text, _ = recognition.read_page_best(path, 1)
                pages = [{"page": 1, "text": text}]
                needs_ocr = not text.strip()
            LOGGER.info("document_read type=%s bytes=%d pages=%d ocr=%s duration_ms=%d",
                        kind, size, len(pages), needs_ocr, _elapsed_ms(started))
            return pages, name, needs_ocr, path
        except DocumentError:
            drop_temp(path)
            raise
        except Exception as problem:             # noqa: BLE001
            drop_temp(path)
            raise DocumentError(
                "broken_file",
                "Не удалось прочитать файл: он повреждён или это не документ.",
                "Загрузите другой файл.") from problem
    except DocumentError as problem:
        LOGGER.warning("document_error code=%s type=%s bytes=%d duration_ms=%d",
                       problem.code, kind, size, _elapsed_ms(started))
        raise
    except Exception as problem:                 # noqa: BLE001
        LOGGER.warning("document_error code=unexpected type=%s bytes=%d duration_ms=%d",
                       kind, size, _elapsed_ms(started))
        raise DocumentError(
            "broken_file",
            "Не удалось прочитать файл: он повреждён или это не документ.",
            "Загрузите другой файл.") from problem
