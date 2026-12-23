# -*- coding: utf-8 -*-
r"""VISION — локальный видящий модуль и перекрёстная проверка чисел.

Один вызов — одна вырезанная картинка, локальная Ollama /api/chat, temperature 0.
Первый (холодный) вызов ждёт 180 секунд, последующие — 90; keep_alive 10m.
Кэш — по хэшу выреза, модели и промпту. Без Ollama модуль тихо выключен.
Смысл документа (`meaning`) обязателен: без него ответ идёт с предупреждением
«Контекст не задан: есть ли контекст для этого документа?». В журнал идут только
идентификатор выреза, тип, длительность и код ошибки.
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
from collections import Counter, OrderedDict
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path

import core
import logging_utils
import settings

COLD_TIMEOUT_SECONDS = 180
WARM_TIMEOUT_SECONDS = 90
KEEP_ALIVE = "10m"
WARM_WINDOW_SECONDS = 600
NUM_PREDICT = 192
NUM_CTX = 4096
CACHE_LIMIT = 128
JOURNAL_DIRNAME = "journal"
JOURNAL_FILENAME = "vision_confirmations.jsonl"
REFERENCE_THRESHOLD = 2
DEFAULT_PROMPT = (
    "Ты — OCR-помощник. На картинке один вырезанный фрагмент документа. "
    "Прочитай только то, что видно. Если это число или сумма — верни только значение. "
    "Не пиши пояснений. Если не видно — верни пустую строку."
)
VARIANT_PROMPT = (
    "Ты — OCR-помощник. На картинке один вырезанный фрагмент документа. "
    "Дай 2–3 варианта прочтения поля в JSON: "
    "{\"variants\": [{\"value\": \"...\", \"probability\": null}]}. "
    "Вероятность указывай только если модель её действительно знает; иначе null. "
    "Не придумывай. Если поле не видно — пустой список."
)
CONTEXT_LABELS = (
    ("document_type", "вид документа"),
    ("field", "поле"),
    ("source", "откуда"),
    ("character_type", "тип знаков"),
    ("meaning", "о чём документ"),
)
LABEL_CONFIRMED = "подтверждено"
LABEL_CHECK = "нужна проверка"
CONTEXT_WARNING = "Контекст не задан: есть ли контекст для этого документа?"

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


def context_text(context):
    """Строка контекста для промпта; без ПДн — вид, поле, источник, знаки, смысл."""
    parts = []
    for key, label in CONTEXT_LABELS:
        value = (context or {}).get(key)
        if value:
            parts.append("%s — %s" % (label, value))
    if not parts:
        return ""
    return "Контекст: " + "; ".join(parts) + ". Учитывай контекст, не придумывай."


def context_warning(context):
    """Смысл документа обязателен; без него — вопрос, а не выдуманный контекст."""
    meaning = (context or {}).get("meaning") if isinstance(context, dict) else None
    if meaning is not None and str(meaning).strip():
        return ""
    return CONTEXT_WARNING


def _with_context_warning(result, context):
    warning = context_warning(context)
    result["context_warning"] = warning or None
    return result


def prompt_with_context(prompt, context=None):
    extra = context_text(context)
    return prompt + ("\n\n" + extra if extra else "")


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


def read_crop(image_bytes, kind="digits", prompt=None, context=None, use_cache=True,
              num_predict=None, timeout=None):
    """Одна вырезанная картинка → один ответ локальной видящей модели."""
    started = time.perf_counter()
    if not image_bytes:
        return _with_context_warning({
            "status": "error", "error": "empty_image", "text": "",
            "seconds": 0.0, "cached": False, "model": settings.vision_model(),
        }, context)
    model = settings.vision_model()
    prompt = prompt_with_context(prompt or DEFAULT_PROMPT, context)
    digest = hashlib.sha256(image_bytes).hexdigest()
    crop_id = digest[:12]
    key = (digest, model, prompt, NUM_PREDICT if num_predict is None else int(num_predict))
    if not is_enabled():
        result = _with_context_warning({
            "status": "disabled", "error": "disabled", "text": "",
            "seconds": 0.0, "cached": False, "model": model,
        }, context)
        _log_call(crop_id, kind, model, False, 0.0, "disabled", "disabled")
        return result
    if use_cache:
        cached = _cache_get(key)
        if cached is not None:
            result = _with_context_warning(
                dict(cached, cached=True, seconds=0.0), context)
            _log_call(crop_id, kind, model, True, 0.0, result["status"], result.get("error"))
            return result
    if not _engine_live():
        result = _with_context_warning({
            "status": "unavailable", "error": "unavailable", "text": "",
            "seconds": 0.0, "cached": False, "model": model,
        }, context)
        _log_call(crop_id, kind, model, False, 0.0, "unavailable", "unavailable")
        return result
    messages = [{
        "role": "user",
        "content": prompt,
        "images": [base64.b64encode(image_bytes).decode("ascii")],
    }]
    payload = _base_payload(
        messages, num_predict=NUM_PREDICT if num_predict is None else int(num_predict))
    try:
        data = _post_chat(payload, timeout if timeout is not None else _timeout_for_call())
    except Exception as problem:      # noqa: BLE001 — ошибка модели не роняет приложение
        error = _error_code(problem)
        seconds = time.perf_counter() - started
        result = _with_context_warning({
            "status": "error", "error": error, "text": "",
            "seconds": seconds, "cached": False, "model": model,
        }, context)
        _log_call(crop_id, kind, model, False, seconds, "error", error)
        return result
    message = data.get("message") or {}
    text = (message.get("content") or "").strip()
    status = "ok" if text else "empty"
    seconds = time.perf_counter() - started
    _mark_warm()
    result = _with_context_warning({
        "status": status,
        "error": None if text else "empty",
        "text": text,
        "seconds": seconds,
        "cached": False,
        "model": model,
        "crop_id": crop_id,
        "crop_hash": digest,
        "kind": kind,
    }, context)
    if status == "ok":
        _cache_put(key, dict(result))
    _log_call(crop_id, kind, model, False, seconds, status, result["error"])
    return result


def _variant(value, probability=None):
    number = parse_number(value)
    return {
        "value": str(value).strip(),
        "number": str(number) if number is not None else None,
        "probability": probability,
        "probability_source": "model" if probability is not None else "not_model",
    }


def parse_variants(text):
    """Разобрать 2–3 варианта из ответа модели; вероятности не выдумывать."""
    raw = (text or "").strip()
    if not raw:
        return []
    match = re.search(r"\{.*\}", raw, flags=re.S)
    if match:
        try:
            data = json.loads(match.group(0))
        except (TypeError, ValueError):
            data = None
        if isinstance(data, dict) and isinstance(data.get("variants"), list):
            items = data["variants"]
        elif isinstance(data, list):
            items = data
        else:
            items = []
        parsed = []
        for item in items[:3]:
            if not isinstance(item, dict):
                continue
            value = str(item.get("value") or "").strip()
            if not value:
                continue
            probability = item.get("probability")
            try:
                probability = None if probability is None else float(probability)
            except (TypeError, ValueError):
                probability = None
            parsed.append(_variant(value, probability))
        if parsed:
            return parsed
    values = []
    for line in raw.replace("```", "").splitlines():
        value = re.sub(r"^\s*\d+[.)]\s*", "", line).strip()
        if not value or value.lower() in ("json", "variants"):
            continue
        values.append(value)
    return [_variant(value) for value in values[:3]]


def read_variants(image_bytes, kind="digits", context=None, use_cache=True):
    """2–3 варианта прочтения одним вызовом; вероятности — только от модели."""
    prompt = VARIANT_PROMPT
    raw = read_crop(image_bytes, kind=kind, prompt=prompt, context=context,
                    use_cache=use_cache)
    if raw["status"] not in ("ok", "empty"):
        return {**raw, "variants": [],
                "probability_note": "вероятность не от модели"}
    variants = parse_variants(raw.get("text"))
    has_probabilities = bool(variants) and all(
        item["probability"] is not None for item in variants)
    result = {
        **raw,
        "status": "ok" if variants else "empty",
        "variants": variants,
        "probability_note": (
            "вероятность от модели (не калибрована)" if has_probabilities
            else "вероятность не от модели"),
    }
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
    """Tesseract + VLM + арифметика: подтверждено только если совпали все три.

    Пока ручного эталона нет, двух источников недостаточно: один из них может
    повторить ошибку другого. Арифметика — независимая третья проверка.
    """
    sources = {}
    for name, value in (("tesseract", tesseract), ("vision", vision),
                        ("arithmetic", arithmetic)):
        parsed = parse_number(value)
        if parsed is not None:
            sources[name] = parsed
    missing = [name for name in ("tesseract", "vision", "arithmetic")
               if name not in sources]
    if missing:
        return {"label": LABEL_CHECK, "reason": "не хватает источника",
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


SENSITIVE_FIELD_WORDS = (
    "фио", "фамили", "имя", "отчество", "адрес", "телефон", "паспорт",
    "снилс", "инн", "счёт", "счет", "карт", "заявител", "плательщик",
    "давлен", "чсс", "пульс", "диагноз", "рост", "вес",
)


def _value_sensitivity(field, value):
    low = (field or "").lower()
    if any(word in low for word in SENSITIVE_FIELD_WORDS):
        return "пдн"
    kind = core.sensitivity_of(field, value)
    if kind in ("пдн", "секрет", "ключ", "идентиф"):
        return kind
    if kind == "оплата" and re.search(r"\d{16}", str(value or "")):
        return "оплата"
    return ""


def _journal_value(field, value):
    kind = _value_sensitivity(field, value)
    if kind:
        return core.mask_value(value, kind), True
    return str(value or ""), False


def journal_path(path=None):
    """Локальный журнал подтверждений: data/journal/vision_confirmations.jsonl."""
    if path is not None:
        return Path(path)
    return Path(settings.data_dir()) / JOURNAL_DIRNAME / JOURNAL_FILENAME


def confirm_reading(crop_hash=None, crop_bytes=None, document_type="", field="",
                    value="", user_label="user", path=None):
    """Записать подтверждение человека; без текста документа и ПДн."""
    if crop_bytes is not None:
        crop_hash = hashlib.sha256(crop_bytes).hexdigest()
    crop_hash = str(crop_hash or "").strip().lower()
    if not re.fullmatch(r"[0-9a-f]{64}", crop_hash):
        raise ValueError("нужен SHA-256 выреза")
    if not str(field or "").strip():
        raise ValueError("нужно название поля")
    safe_value, redacted = _journal_value(field, value)
    record = {
        "crop_hash": crop_hash,
        "document_type": str(document_type or "").strip(),
        "field": str(field).strip(),
        "value": safe_value,
        "redacted": redacted,
        "user_label": str(user_label or "user").strip()[:64],
        "date": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    target = journal_path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, ensure_ascii=False) + "\n")
    return record


def load_confirmations(path=None):
    target = journal_path(path)
    if not target.exists():
        return []
    records = []
    with target.open(encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if not line:
                continue
            try:
                item = json.loads(line)
            except (TypeError, ValueError):
                continue
            if isinstance(item, dict):
                records.append(item)
    return records


def reference_reading(crop_hash, document_type="", field="",
                      threshold=REFERENCE_THRESHOLD, path=None):
    """После 2–3 подтверждений — «эталонное прочтение» поля."""
    records = [item for item in load_confirmations(path)
               if item.get("crop_hash") == crop_hash
               and item.get("document_type", "") == str(document_type or "")
               and item.get("field", "") == str(field or "")]
    if not records:
        return {"status": "waiting", "label": LABEL_CHECK, "value": None,
                "count": 0, "threshold": threshold, "distinct_users": 0}
    if any(item.get("redacted") for item in records):
        return {"status": "redacted", "label": LABEL_CHECK, "value": None,
                "count": len(records), "threshold": threshold,
                "distinct_users": len({item.get("user_label") for item in records})}
    keys = {}
    for item in records:
        value = item.get("value")
        number = parse_number(value)
        keys[item.get("value")] = "num:" + str(number) if number is not None else "str:" + str(value)
    counts = Counter(keys.values())
    top_count = max(counts.values())
    winners = [key for key, count in counts.items() if count == top_count]
    distinct_users = len({item.get("user_label") for item in records})
    if top_count < threshold:
        return {"status": "waiting", "label": LABEL_CHECK,
                "value": records[0].get("value") if len(winners) == 1 else None,
                "count": top_count, "threshold": threshold,
                "distinct_users": distinct_users}
    if len(winners) > 1:
        return {"status": "conflict", "label": LABEL_CHECK, "value": None,
                "count": top_count, "threshold": threshold,
                "distinct_users": distinct_users}
    winner_key = winners[0]
    winner_value = next(item.get("value") for item in records
                        if keys.get(item.get("value")) == winner_key)
    return {"status": "reference", "label": "эталонное прочтение",
            "value": winner_value, "count": top_count, "threshold": threshold,
            "distinct_users": distinct_users}


def autofill_reference(crop_hash, document_type="", field="",
                       threshold=REFERENCE_THRESHOLD, path=None):
    """Вернуть готовое значение для автоподстановки или None."""
    result = reference_reading(crop_hash, document_type=document_type, field=field,
                               threshold=threshold, path=path)
    if result["status"] == "reference":
        return {"field": field, "value": result["value"], "source": "reference",
                "label": result["label"], "status": result["status"]}
    return {"field": field, "value": None, "source": None,
            "label": result["label"], "status": result["status"]}


def _arithmetic_for(field, value, volume=None, tariff=None, total=None):
    low = (field or "").lower()
    if any(word in low for word in ("итог", "сумма", "total", "к оплате")):
        if volume is not None and tariff is not None:
            return check_arithmetic(volume, tariff, value)
    elif any(word in low for word in ("объ", "объем", "volume", "показан")):
        if tariff is not None and total is not None:
            return check_arithmetic(value, tariff, total)
    elif any(word in low for word in ("тариф", "tariff")):
        if volume is not None and total is not None:
            return check_arithmetic(volume, value, total)
    return {"label": LABEL_CHECK, "reason": "арифметика не применима",
            "expected": None, "total": None, "difference": None}


def _previous_for(value, previous_readings):
    if previous_readings is None:
        return {"label": None, "reason": "нет прошлых показаний"}
    if not isinstance(previous_readings, (list, tuple)):
        previous_readings = [previous_readings]
    previous = [parse_number(item) for item in previous_readings]
    previous = [item for item in previous if item is not None]
    current = parse_number(value)
    if current is None or not previous:
        return {"label": LABEL_CHECK, "reason": "нет числа для сверки"}
    if current < max(previous):
        return {"label": LABEL_CHECK, "reason": "меньше прошлого показания",
                "previous": str(max(previous)), "value": str(current)}
    return {"label": LABEL_CONFIRMED, "reason": "не меньше прошлого показания",
            "previous": str(max(previous)), "value": str(current)}


def review_handwriting(image_bytes, field, context=None, volume=None, tariff=None,
                       total=None, previous_readings=None, use_cache=True):
    """Рукопись: вырез → VLM → арифметика и прошлые показания → человек."""
    variants = read_variants(image_bytes, kind="handwriting", context=context,
                             use_cache=use_cache)
    if variants["status"] not in ("ok", "empty"):
        return {**variants, "candidates": [], "needs_human": True}
    candidates = []
    for item in variants.get("variants") or []:
        value = item["value"]
        candidates.append({
            "value": value,
            "probability": item.get("probability"),
            "probability_source": item.get("probability_source", "not_model"),
            "arithmetic": _arithmetic_for(field, value, volume=volume,
                                          tariff=tariff, total=total),
            "previous": _previous_for(value, previous_readings),
            "label": LABEL_CHECK,
        })
    return {
        "status": "ok" if candidates else "empty",
        "field": field,
        "candidates": candidates,
        "needs_human": True,
        "crop_hash": variants.get("crop_hash"),
        "probability_note": variants.get("probability_note"),
        "seconds": variants.get("seconds"),
        "cached": variants.get("cached"),
        "model": variants.get("model"),
        "context_warning": variants.get("context_warning"),
    }
