# -*- coding: utf-8 -*-
r"""Настройки продукта из переменных окружения.

Приоритет: переменная окружения → безопасное значение по умолчанию.
Ничего не читает из сети и не хранит секретов.
"""
import os
import tempfile
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent

ENV_NAMES = (
    "OLLAMA_URL",
    "OLLAMA_TEXT_MODEL",
    "OLLAMA_VECTOR_MODEL",
    "TESSERACT_PATH",
    "MAX_UPLOAD_MB",
    "DATA_DIR",
    "TEMP_DIR",
    "LOG_LEVEL",
    "ENABLE_VISION",
    "VISION_MODEL",
)


def _env(name, default):
    value = os.environ.get(name)
    return value if value not in (None, "") else default


def ollama_url():
    return _env("OLLAMA_URL", "http://127.0.0.1:11434").rstrip("/")


def ollama_text_model():
    return _env("OLLAMA_TEXT_MODEL", "qwen2.5:3b")


def ollama_vector_model():
    return _env("OLLAMA_VECTOR_MODEL", "bge-m3")


def vision_enabled():
    value = _env("ENABLE_VISION", "1").strip().lower()
    return value not in ("0", "false", "no", "off", "нет")


def vision_model():
    return _env("VISION_MODEL", "qwen2.5vl:3b")


def tesseract_path():
    return _env("TESSERACT_PATH", r"C:\Program Files\Tesseract-OCR\tesseract.exe")


def max_upload_mb():
    raw = _env("MAX_UPLOAD_MB", "50")
    try:
        value = int(raw)
    except (TypeError, ValueError):
        return 50
    return value if value > 0 else 50


def data_dir():
    return _env("DATA_DIR", str(ROOT_DIR / "data"))


def temp_dir():
    raw = _env("TEMP_DIR", "")
    if raw:
        candidate = Path(raw)
        if candidate.is_dir():
            return str(candidate)
    return tempfile.gettempdir()


def log_level():
    return _env("LOG_LEVEL", "warning").upper()
