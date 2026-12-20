# -*- coding: utf-8 -*-
r"""VISION — локальный видящий модуль и перекрёстная проверка чисел.

Один вызов — одна вырезанная картинка, локальная Ollama /api/chat, temperature 0.
Первый (холодный) вызов ждёт 180 секунд, последующие — 90; keep_alive 10m.
Кэш — по хэшу выреза, модели и промпту. Без Ollama модуль тихо выключен.
В журнал идут только идентификатор выреза, тип, длительность и код ошибки.
"""
import base64
import hashlib
import json
import re
import socket
import threading
import time
import urllib.error
import urllib.request
from collections import OrderedDict
from decimal import Decimal, InvalidOperation

import logging_utils
import settings

COLD_TIMEOUT_SECONDS = 180
WARM_TIMEOUT_SECONDS = 90
KEEP_ALIVE = "10m"
WARM_WINDOW_SECONDS = 600
NUM_PREDICT = 192
NUM_CTX = 4096
CACHE_LIMIT = 128
DEFAULT_PROMPT = (
    "Ты — OCR-помощник. На картинке один вырезанный фрагмент документа. "
    "Прочитай только то, что видно. Если это число или сумма — верни только значение. "
    "Не пиши пояснений. Если не видно — верни пустую строку."
)
LABEL_CONFIRMED = "подтверждено"
LABEL_CHECK = "нужна проверка"

LOGGER = logging_utils.get_logger("vision")
_CACHE = OrderedDict()
_CACHE_LOCK = threading.Lock()
_STATE = {"warm": False, "last_ok": 0.0}


def is_enabled():
    """Включён ли видящий модуль настройкой ENABLE_VISION."""
    return settings.vision_enabled()


def _engine_live(timeout=3):
    """Локальный Ollama отвечает; при недоступности модуль тихо выключается."""
    try:
        with urllib.request.urlopen(settings.ollama_url() + "/api/tags",
                                    timeout=timeout) as response:
            return response.status == 200
    except Exception:      # noqa: BLE001 — движка нет: это не ошибка приложения
        return False


def available():
    """Включён и локальный движок доступен."""
    return is_enabled() and _engine_live()


def is_warm():
    """Модель недавно отвечала; после паузы считаем вызов холодным."""
    return bool(_STATE["warm"]
                and time.monotonic() - _STATE["last_ok"] < WARM_WINDOW_SECONDS)


def _timeout_for_call():
    return WARM_TIMEOUT_SECONDS if is_warm() else COLD_TIMEOUT_SECONDS


def _mark_warm():
    _STATE["warm"] = True
    _STATE["last_ok"] = time.monotonic()


def _reset_state():
    _STATE["warm"] = False
    _STATE["last_ok"] = 0.0


def _post_chat(payload, timeout):
    """POST /api/chat. Вынесено отдельно, чтобы тесты не ходили в сеть."""
    request = urllib.request.Request(
        settings.ollama_url() + "/api/chat",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def _error_code(problem):
    if isinstance(problem, urllib.error.HTTPError):
        return "http_%s" % problem.code
    if isinstance(problem, urllib.error.URLError):
        if isinstance(problem.reason, (TimeoutError, socket.timeout)):
            return "timeout"
        return "connection"
    if isinstance(problem, (TimeoutError, socket.timeout)):
        return "timeout"
    if isinstance(problem, json.JSONDecodeError):
        return "bad_json"
    return "io"


def _cache_get(key):
    with _CACHE_LOCK:
        value = _CACHE.get(key)
        if value is not None:
            _CACHE.move_to_end(key)
        return value


def _cache_put(key, value):
    with _CACHE_LOCK:
        _CACHE[key] = value
        _CACHE.move_to_end(key)
        while len(_CACHE) > CACHE_LIMIT:
            _CACHE.popitem(last=False)


def clear_cache():
    with _CACHE_LOCK:
        _CACHE.clear()


def _log_call(crop_id, kind, model, cached, seconds, status, error=None):
    LOGGER.info("vision_call id=%s kind=%s model=%s cached=%s seconds=%.3f "
                "status=%s error=%s", crop_id, kind, model, cached, seconds,
                status, error or "-")


def _base_payload(messages, keep_alive=KEEP_ALIVE, num_predict=NUM_PREDICT):
    return {
        "model": settings.vision_model(),
        "messages": messages,
        "stream": False,
        "keep_alive": keep_alive,
        "options": {"temperature": 0, "num_predict": num_predict,
                    "num_ctx": NUM_CTX},
    }


def warm_up():
    """Прогреть модель и оставить её в памяти на keep_alive 10m."""
    if not is_enabled():
        return {"status": "disabled", "error": "disabled", "seconds": 0.0}
    if not _engine_live():
        return {"status": "unavailable", "error": "unavailable", "seconds": 0.0}
    started = time.perf_counter()
    payload = _base_payload([{"role": "user", "content": "Ответь одним словом: готово."}],
                            num_predict=1)
    try:
        _post_chat(payload, COLD_TIMEOUT_SECONDS)
    except Exception as problem:      # noqa: BLE001 — модуль не должен ронять приложение
        error = _error_code(problem)
        LOGGER.info("vision_warm_up seconds=%.3f status=error error=%s",
                    time.perf_counter() - started, error)
        return {"status": "error", "error": error,
                "seconds": time.perf_counter() - started}
    _mark_warm()
    seconds = time.perf_counter() - started
    LOGGER.info("vision_warm_up seconds=%.3f status=ok", seconds)
    return {"status": "ok", "error": None, "seconds": seconds,
            "model": settings.vision_model()}


def read_crop(image_bytes, kind="digits", prompt=None, use_cache=True):
    """Одна вырезанная картинка → один ответ локальной видящей модели."""
    started = time.perf_counter()
    if not image_bytes:
        return {"status": "error", "error": "empty_image", "text": "",
                "seconds": 0.0, "cached": False, "model": settings.vision_model()}
    model = settings.vision_model()
    prompt = prompt or DEFAULT_PROMPT
    digest = hashlib.sha256(image_bytes).hexdigest()
    crop_id = digest[:12]
    key = (digest, model, prompt)
    if not is_enabled():
        result = {"status": "disabled", "error": "disabled", "text": "",
                  "seconds": 0.0, "cached": False, "model": model}
        _log_call(crop_id, kind, model, False, 0.0, "disabled", "disabled")
        return result
    if use_cache:
        cached = _cache_get(key)
        if cached is not None:
            result = dict(cached, cached=True, seconds=0.0)
            _log_call(crop_id, kind, model, True, 0.0, result["status"], result.get("error"))
            return result
    if not _engine_live():
        result = {"status": "unavailable", "error": "unavailable", "text": "",
                  "seconds": 0.0, "cached": False, "model": model}
        _log_call(crop_id, kind, model, False, 0.0, "unavailable", "unavailable")
        return result
    messages = [{
        "role": "user",
        "content": prompt,
        "images": [base64.b64encode(image_bytes).decode("ascii")],
    }]
    payload = _base_payload(messages)
    try:
        data = _post_chat(payload, _timeout_for_call())
    except Exception as problem:      # noqa: BLE001 — ошибка модели не роняет приложение
        error = _error_code(problem)
        seconds = time.perf_counter() - started
        result = {"status": "error", "error": error, "text": "",
                  "seconds": seconds, "cached": False, "model": model}
        _log_call(crop_id, kind, model, False, seconds, "error", error)
        return result
    message = data.get("message") or {}
    text = (message.get("content") or "").strip()
    status = "ok" if text else "empty"
    seconds = time.perf_counter() - started
    _mark_warm()
    result = {
        "status": status,
        "error": None if text else "empty",
        "text": text,
        "seconds": seconds,
        "cached": False,
        "model": model,
        "crop_id": crop_id,
        "kind": kind,
    }
    if status == "ok":
        _cache_put(key, dict(result))
    _log_call(crop_id, kind, model, False, seconds, status, result["error"])
    return result


def parse_number(value):
    """Строка/число → Decimal или None. Понимает «3 200,40» и «3200.40»."""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        try:
            return Decimal(str(value))
        except Exception:      # noqa: BLE001
            return None
    text = str(value).strip()
    if not text:
        return None
    text = text.replace("\u00a0", " ").replace("\u202f", " ")
    text = re.sub(r"(?<=\d)\s+(?=\d)", "", text)
    text = text.replace("₽", "").replace("руб.", "").replace("р.", "")
    if "," in text and "." in text:
        if text.rfind(",") > text.rfind("."):
            text = text.replace(".", "").replace(",", ".")
        else:
            text = text.replace(",", "")
    elif "," in text:
        text = text.replace(",", ".")
    match = re.search(r"[-+]?\d+(?:\.\d+)?", text)
    if not match:
        return None
    try:
        return Decimal(match.group(0))
    except InvalidOperation:
        return None


def check_arithmetic(volume, tariff, total, tolerance="0.01"):
    """Объём × тариф против итога. Возвращает метку и разницу."""
    quantity = parse_number(volume)
    price = parse_number(tariff)
    actual = parse_number(total)
    if quantity is None or price is None or actual is None:
        return {"label": LABEL_CHECK, "reason": "не хватает числа",
                "expected": None, "total": None, "difference": None}
    expected = quantity * price
    difference = abs(expected - actual)
    confirmed = difference <= Decimal(str(tolerance))
    return {
        "label": LABEL_CONFIRMED if confirmed else LABEL_CHECK,
        "reason": "объём × тариф = итог" if confirmed else "итог не сошёлся",
        "expected": str(expected),
        "total": str(actual),
        "difference": str(difference),
    }


def cross_check(tesseract=None, vision=None, arithmetic=None):
    """Tesseract + VLM + арифметика: подтверждено, если совпали все доступные.

    Один источник подтверждением не считается: нужен хотя бы второй.
    """
    sources = {}
    for name, value in (("tesseract", tesseract), ("vision", vision),
                        ("arithmetic", arithmetic)):
        parsed = parse_number(value)
        if parsed is not None:
            sources[name] = parsed
    missing = [name for name in ("tesseract", "vision", "arithmetic")
               if name not in sources]
    if len(sources) < 2:
        return {"label": LABEL_CHECK, "reason": "мало источников",
                "sources": {name: str(value) for name, value in sources.items()},
                "missing": missing}
    values = list(sources.values())
    if all(value == values[0] for value in values[1:]):
        return {"label": LABEL_CONFIRMED, "reason": "источники совпали",
                "sources": {name: str(value) for name, value in sources.items()},
                "missing": missing}
    return {"label": LABEL_CHECK, "reason": "есть расхождение",
            "sources": {name: str(value) for name, value in sources.items()},
            "missing": missing}
