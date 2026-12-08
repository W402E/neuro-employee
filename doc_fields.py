# -*- coding: utf-8 -*-
r"""DOC_FIELDS — поля документа без служебных блоков и обрезанных значений (08.12.2026).

Зачем: прежние правила искали ИНН, суммы и даты по всему тексту. На квитанциях
мелким шрифтом печатают предупреждения («при обнаружении несанкционированного
вмешательства… на основании ПП РФ № 354»), и числа оттуда попадали в поля
документа. Здесь три исправления:

  1. служебные блоки (предупреждения, сноски, условия) вырезаются до поиска полей;
  2. «получатель» берётся только по названию организации, а не по расчётному периоду
     и не по номеру счёта;
  3. адрес и другие значения проверяются на длину и ключевые слова; сомнительное
     значение не обрезается, а становится None с пометкой «обрезано».

Приоритет № 1 — QR-код: если в нём есть название, ИНН, КПП и счёт, они главнее текста.

Главное правило дома: код решает, модель предлагает. Поэтому ИНН и КПП не просто
находятся, а проверяются по контрольным разрядам (codes.py); неверный — None.

Запуск самопроверки: python doc_fields.py
"""
import re
import sys

import codes

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:      # noqa: BLE001
    pass

# Служебные фразы: строка с ними — предупреждение, сноска или условие.
# Правило 1: из таких блоков поля документа не извлекаются.
MARKERS = (
    "при обнаружении", "на основании", "в соответствии с", "согласно",
    "предупрежд", "внимание", "примечание", "обратите внимание",
    "не является", "дисклеймер", "сноска", "ответственность за",
    "в случае", "если ", "не подлежит",
)

# Метки полей: если строка начинается с такой метки, это уже не продолжение
# предупреждения, а данные — их не вырезаем даже после служебной строки.
FIELD_LABELS = (
    "инн", "кпп", "р/с", "расч", "получател", "адрес", "итого", "к оплате",
    "сумма", "период", "лицевой", "бик", "к/с",
)

MONTHS = {"январ": 1, "феврал": 2, "март": 3, "апрел": 4, "ма": 5, "июн": 6,
          "июл": 7, "август": 8, "сентябр": 9, "октябр": 10, "ноябр": 11, "декабр": 12}

# Ключевые слова адреса: без них значение считается обрезанным (правило 3).
ADDRESS_WORDS = ("улица", "ул.", "дом", "д.", "город", "г.", "обл", "пер.", "переулок",
                 "пр-кт", "проспект", "шоссе", "наб.", "проезд", "кв.", "корп.", "стр.",
                 "пос.", "пгт", "деревня", "д.")


def service_lines(text):
    """Пометить строки, которые нельзя читать как поля (правило 1).

    Возвращает список True/False по строкам. Служебная строка — та, где есть
    фраза-маркер. Следующая за ней строка тоже служебная, если у неё нет метки
    поля (предупреждение часто переносится на вторую строку).
    """
    lines = (text or "").splitlines()
    flags = []
    previous_service = False
    for line in lines:
        lowered = line.strip().lower()
        has_marker = any(marker in lowered for marker in MARKERS)
        looks_like_field = any(lowered.startswith(label) for label in FIELD_LABELS)
        if has_marker:
            flags.append(True)
        elif previous_service and not looks_like_field and len(lowered) < 120:
            # предупреждение часто переносится на вторую строку — она тоже служебная
            flags.append(True)
        else:
            flags.append(False)
        previous_service = flags[-1]
    return flags


def clean_text(text):
    """Текст без служебных строк — по нему ищем поля."""
    lines = (text or "").splitlines()
    flags = service_lines(text)
    return "\n".join(line for line, flag in zip(lines, flags) if not flag)


def _field(value, source="текст", note=""):
    """Одно поле: значение или None, откуда взято и почему."""
    return {"value": value, "source": source if value is not None else "", "note": note}


def _number(text):
    """«2 494,71» → 2494.71."""
    if text is None:
        return None
    cleaned = re.sub(r"[\s\u00a0]", "", str(text)).replace(",", ".")
    try:
        return float(cleaned)
    except ValueError:
        return None


def find_inn(text):
    """ИНН: только из чистого текста и только с верным контрольным разрядом."""
    match = re.search(r"(?i)ИНН[\s:№]*(\d{10}|\d{12})", text or "")
    if not match:
        return _field(None, note="не найдено")
    value = codes.digits_only(match.group(1))
    if not codes.inn_valid(value):
        # Правило 5: неверное значение не показываем как поле.
        return _field(None, note="контрольный разряд не сходится")
    return _field(value)


def find_kpp(text):
    match = re.search(r"(?i)КПП[\s:№]*(\d{9})", text or "")
    if not match:
        return _field(None, note="не найдено")
    value = match.group(1)
    if not codes.kpp_valid(value):
        return _field(None, note="формат КПП не сходится")
    return _field(value)


def find_account(text):
    """Расчётный счёт: ровно 20 цифр, только из чистого текста."""
    match = re.search(r"(?i)(?:р/с|расч[её]тный\s+сч[её]т|сч[её]т)[\s:№]*(\d{20})", text or "")
    if not match:
        return _field(None, note="не найдено")
    return _field(match.group(1))


def find_total(text):
    """Итоговая сумма: «итого к оплате», «к оплате», «всего начислено»."""
    pattern = (r"(?i)(?:итого\s+к\s+оплате|к\s+оплате|всего\s+начислено)"
               r"[^\d]{0,25}(\d[\d\s\u00a0]{0,15}[,.]\d{2})")
    match = re.search(pattern, text or "")
    if not match:
        return _field(None, note="не найдено")
    value = _number(match.group(1))
    if value is None or value <= 0:
        return _field(None, note="сумма не разобрана")
    return _field(value)


def find_period(text):
    """Расчётный период: «ноябрь 2026» или «01.11.2026»."""
    match = re.search(r"(?i)((?:январ|феврал|март|апрел|ма[йя]|июн|июл|август|сентябр|"
                      r"октябр|ноябр|декабр)\w*)\s+(\d{4})", text or "")
    if match:
        return _field("%s %s" % (match.group(1).capitalize(), match.group(2)))
    # Обратный порядок — «ЗА 2026, Ноябрь»: так печатают на бланках ЕИРЦ.
    match = re.search(r"(?i)(\d{4})\s*,?\s*((?:январ|феврал|март|апрел|ма[йя]|июн|июл|"
                      r"август|сентябр|октябр|ноябр|декабр)\w*)", text or "")
    if match:
        return _field("%s %s" % (match.group(2).capitalize(), match.group(1)))
    match = re.search(r"\b(\d{2})[.](\d{2})[.](\d{4})\b", text or "")
    if match:
        day, month, year = int(match.group(1)), int(match.group(2)), int(match.group(3))
        # Правило 5: дата вне разумных границ — не дата документа.
        if 1 <= day <= 31 and 1 <= month <= 12 and 2000 <= year <= 2035:
            return _field("%02d.%02d.%04d" % (day, month, year))
    return _field(None, note="не найдено")


# Метки другого поля внутри строки: OCR часто склеивает адрес и итог в одну строку.
# Обрезаем значение там, где начинается чужое поле, — иначе в адрес попадёт сумма.
FOREIGN_IN_LINE = ("всего начислено", "итого", "к оплате", "начислено", "площадь",
                   "лицевой счёт", "лицевой счет", "период")


def _address_ok(value):
    """Годится ли значение в адрес: (да/нет, причина отказа)."""
    if len(value) < 5:
        return False, "обрезано: короче 5 знаков"
    if not any(word in value.lower() for word in ADDRESS_WORDS):
        return False, "обрезано: нет слов адреса (улица, дом, город…)"
    return True, ""


def _cut_foreign(value):
    """Обрезать строку там, где начинается другое поле (склейка строк на фото)."""
    lowered = value.lower()
    cut = len(value)
    for marker in FOREIGN_IN_LINE:
        index = lowered.find(marker)
        if index > 0:
            cut = min(cut, index)
    return value[:cut].strip(" ,.;|")


def find_address(text):
    """Адрес: минимум 5 знаков и хотя бы одно ключевое слово (правило 3).

    Если строка «адрес…» обрезана (например, «помещения: п»), адрес часто
    продолжается на следующей строке — пробуем её ровно один раз.
    """
    lines = (text or "").splitlines()
    for index, line in enumerate(lines):
        match = re.search(r"(?i)адрес(?:\s+[а-яё]+){0,3}\s*:?\s*(.*)", line)
        if not match:
            continue
        value = _cut_foreign(match.group(1).strip(" ,.;|"))
        ok, reason = _address_ok(value)
        if ok:
            return _field(value)
        # Правило 32: одна попытка на следующей строке, и только если там не другое поле.
        if index + 1 < len(lines):
            following = lines[index + 1].strip()
            if not any(following.lower().startswith(label) for label in FIELD_LABELS):
                candidate = _cut_foreign(following)
                ok_next, reason_next = _address_ok(candidate)
                if ok_next:
                    return _field(candidate, note="со второй строки")
                return _field(None, note=reason_next)
        return _field(None, note=reason)
    return _field(None, note="не найдено")


def find_recipient(text):
    """Получатель: только явное название организации (правило 2).

    Название без организационно-правовой формы, строка «За ноябрь 2026»,
    номер счёта и расчётный период получателем не считаются.
    """
    pattern = (r"(?i)\b(?:ООО|ОАО|ЗАО|ПАО|МУП|ГУП|ФГУП|ТСЖ|ЖСК|НКО|АО|ИП)\s*"
               r"[«\"']?([^«»\"'\n,;()]{2,80})")
    for match in re.finditer(pattern, text or ""):
        value = match.group(1).strip(" «»\"'.,")
        lowered = value.lower()
        if len(value) < 2:
            continue
        # Правило 2: расчётный период — не получатель.
        if re.search(r"(?i)\bза\s+(январ|феврал|март|апрел|ма[йя]|июн|июл|август|"
                     r"сентябр|октябр|ноябр|декабр)\w*\s+\d{4}", lowered):
            continue
        # Правило 2: номер счёта или длинный номер — не получатель.
        if re.search(r"\d{8,}", value):
            continue
        if "период" in lowered or "счёт" in lowered or "счет" in lowered:
            continue
        return _field(value)
    return _field(None, note="название организации не найдено")


def parse_qr(text):
    """QR квитанции → поля. Стандарт ЖКХ: «ST00012|Name=…|PayeeINN=…|…»."""
    if not text:
        return {}
    payload = str(text).strip()
    if not payload.upper().startswith("ST") and "|" not in payload:
        return {}
    result = {}
    for part in payload.split("|"):
        if "=" not in part:
            continue
        key, value = part.split("=", 1)
        result[key.strip().lower()] = value.strip()
    mapping = {"name": ("name", "наименование"),
               "payeeinn": ("inn", "инн"), "inn": ("inn", "инн"),
               "kpp": ("kpp", "кпп"),
               "personalacc": ("account", "лицевой счёт"), "account": ("account", "счёт"),
               "sum": ("total", "сумма")}
    fields = {}
    for key, (target, _) in mapping.items():
        if key in result and result[key]:
            value = result[key]
            # В стандарте ЖКХ Sum печатают в копейках: «249471» = 2 494,71 ₽.
            if target == "total" and value.isdigit() and len(value) >= 3:
                value = "%s.%s" % (value[:-2], value[-2:])
            fields[target] = value
    return fields


def extract_fields(text, qr_text=None):
    """Все поля документа: из QR (приоритет) и из чистого текста.

    Правило 4: данные QR-кода главнее текста — по ним и платят.
    Правило 5: сомнительное значение → None с пометкой, а не обрезанное.
    """
    cleaned = clean_text(text)
    result = {
        "recipient": find_recipient(cleaned),
        "inn": find_inn(cleaned),
        "kpp": find_kpp(cleaned),
        "account": find_account(cleaned),
        "total": find_total(cleaned),
        "period": find_period(cleaned),
        "address": find_address(cleaned),
    }
    qr = parse_qr(qr_text)
    source = {"recipient": "name", "inn": "inn", "kpp": "kpp",
              "account": "account", "total": "total"}
    for field, qr_key in source.items():
        if qr.get(qr_key):
            value = qr[qr_key]
            if field == "total":
                value = _number(value)
                if value is None:
                    continue
            result[field] = _field(value, source="QR", note="из QR-кода квитанции")
    if "address" in qr:
        result["address"] = _field(qr["address"], source="QR", note="из QR-кода квитанции")
    return result


# ------------------------------------------------------------------------------------ тесты
GOOD_TEXT = """Квитанция за ноябрь 2026
Получатель: ООО «УК Скуратово»
ИНН 7707083893 КПП 773601001
Р/с 40702810000000012345
Адрес: Тульская обл., г. Тула, ул. Ленина, д. 5, кв. 12
Итого к оплате: 2 494,71
"""

WARNING_TEXT = """Квитанция за ноябрь 2026
Получатель: ООО «УК Скуратово»
При обнаружении несанкционированного вмешательства в работу прибора учёта
составляется акт на основании ПП РФ № 354 от 06.05.2011, сумма 1 234,56,
согласно приложению ИНН 1234567890.
"""

BAD_RECIPIENT_TEXT = """Получатель: За ноябрь 2026
Счёт 40702810000000012345
ИНН 7707083893
"""

TRUNCATED_ADDRESS_TEXT = """Получатель: МУП «Теплосеть»
Адрес: Тул
Итого к оплате: 12.50
"""

QR_TEXT = "Квитанция за ноябрь 2026\nПолучатель: За ноябрь 2026\n"
QR_PAYLOAD = ("ST00012|Name=ООО УК Скуратово|PayeeINN=7707083893|KPP=773601001|"
              "PersonalAcc=40702810000000012345|Sum=2494.71")

ADDRESS_SECOND_LINE_TEXT = """Получатель: МУП «Теплосеть»
Адрес: помещения: п
ул. Ленина, д. 15, кв. 3, г. Чернь
Итого к оплате: 340.00
"""

ADDRESS_THEN_FIELD_TEXT = """Адрес: помещения: п
получатель: ООО «УК Скуратово»
Итого к оплате: 100.00
"""

ADDRESS_MERGED_TEXT = """Адрес: помещения: п
Заводская ул. 3, кв. 24 Всего начислено: 2 494,71
"""

CASES = [
    ("хороший документ", GOOD_TEXT, None, {
        "recipient": "УК Скуратово", "inn": "7707083893", "kpp": "773601001",
        "account": "40702810000000012345", "total": 2494.71, "period": "Ноябрь 2026"}),
    ("только предупреждение", WARNING_TEXT, None, {
        # Главная проверка правила 1: ИНН и сумма есть только в предупреждении —
        # значит, полями документа они не считаются.
        "inn": None, "total": None, "recipient": "УК Скуратово"}),
    ("получатель-период", BAD_RECIPIENT_TEXT, None, {
        "recipient": None, "account": "40702810000000012345", "inn": "7707083893"}),
    ("обрезанный адрес", TRUNCATED_ADDRESS_TEXT, None, {
        "address": None, "recipient": "Теплосеть", "total": 12.5}),
    ("адрес со второй строки", ADDRESS_SECOND_LINE_TEXT, None, {
        "address": "ул. Ленина, д. 15, кв. 3, г. Чернь", "recipient": "Теплосеть"}),
    ("вторая строка — другое поле", ADDRESS_THEN_FIELD_TEXT, None, {
        "address": None, "recipient": "УК Скуратово"}),
    ("адрес склеен с суммой", ADDRESS_MERGED_TEXT, None, {
        "address": "Заводская ул. 3, кв. 24"}),
    ("QR главнее текста", QR_TEXT, QR_PAYLOAD, {
        "recipient": "ООО УК Скуратово", "inn": "7707083893", "kpp": "773601001",
        "account": "40702810000000012345", "total": 2494.71}),
]


def _same(expected, actual):
    """Сравнение с учётом того, что сумма — число, а остальное — текст."""
    if expected is None:
        return actual is None
    if isinstance(expected, (int, float)):
        return actual is not None and abs(float(actual) - float(expected)) < 0.005
    return str(actual or "").strip() == str(expected)


def main():
    failed = 0
    checked = 0
    for name, text, qr, expected in CASES:
        fields = extract_fields(text, qr)
        problems = []
        for field, want in expected.items():
            checked += 1
            got = fields[field]["value"]
            if not _same(want, got):
                problems.append("%s: ждали %r, получили %r (%s)"
                                % (field, want, got, fields[field]["note"]))
        status = "ок" if not problems else "ПРОВАЛ"
        if problems:
            failed += 1
        print("%-22s %s" % (name, status))
        for field in expected:
            print("   %-10s %r  ← %s" % (field, fields[field]["value"],
                                         fields[field]["source"] or fields[field]["note"]))
        for problem in problems:
            print("   ", problem)
    print("\nпроверок: %d, случаев с провалом: %d" % (checked, failed))
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
