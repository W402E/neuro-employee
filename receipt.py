# -*- coding: utf-8 -*-
"""RECEIPT — чтение квитанции (платёжного документа) в поля и проверка её арифметики (30.11.2026).

Слово пользователя: «сверить пришедшую квитанцию с расчётом; если что-то не так — написать
заявление». Значит, сначала квитанцию надо **прочитать полями**, а не «на глаз»:

  * период, лицевой счёт, адрес (Пдн — маскируются при показе);
  * площадь помещения, число проживающих, площадь дома;
  * по каждой услуге: единица, объём, тариф, сумма;
  * итог к оплате, задолженность, аванс, последняя оплата.

Проверки считает код, а не модель:
  * каждая строка услуги: объём × тариф должно дать сумму (± 0,02 ₽);
  * сумма услуг должна дать итог к оплате (± 0,02 ₽).

Правило дома: «модель предлагает — правило решает». Здесь модель не нужна совсем.
"""
import os
import re

NUMBER = r"-?(?:\d{1,3}(?:[ \u00a0]\d{3})+|\d+)(?:[.,]\d+)?"

UNITS = ("ГКал", "Гкал", "Гкал.", "гкал", "м3", "м³", "куб.м", "куб. м", "кВт·ч", "кВт.ч",
           "кВтч", "ГДж", "ГДж.")

# Одна и та же услуга в квитанции печатается по-разному («ГКал» и «Гкал», «м3» и «м³»).
# Для подбора тарифа из прошлой строки важен вид величины, а не написание единицы:
# иначе тариф тепла не найдётся из-за одной буквы, а тариф воды перетечёт в тепло.
UNIT_KIND = {
    "ГКал": "тепло", "Гкал": "тепло", "Гкал.": "тепло", "гкал": "тепло",
    "м3": "volume", "м³": "volume", "куб.м": "volume", "куб. м": "volume",
    "кВт·ч": "электро", "кВт.ч": "электро", "кВтч": "электро",
    "ГДж": "дж", "ГДж.": "дж",
}


def _number(text):
    """«2 494,71» → 2494.71; «5 347.41» → 5347.41."""
    if text is None:
        return None
    clean = re.sub(r"[\s\u00a0]", "", str(text)).replace(",", ".")
    try:
        return float(clean)
    except ValueError:
        return None


def _all_numbers(line):
    """Все числа строки по порядку, с позициями (чтобы потом понять, что где)."""
    found = []
    for match_item in re.finditer(NUMBER, line):
        value = _number(match_item.group(0))
        if value is not None:
            found.append((match_item.start(), match_item.end(), value,
                            match_item.group(0).strip()))
    return found


def mask(value, visible=3):
    """Строка под маской: оставляем начало и число знаков, а не сами данные."""
    text = str(value or "")
    if len(text) <= visible:
        return "•••"
    return text[:visible] + "…" + str(len(text)) + " знаков"


def parse_receipt(text):
    """Текст квитанции → поля. Возвращает словарь; отсутствующие поля — None."""
    field = {"period": None, "account": None, "address": None,
            "area_room": None, "residents": None, "area_house": None,
            "charged_total": None, "payable_total": None, "debt": None,
            "advance": None, "last_payment": None, "date_paid": None,
            "services": [], "checks": {}}

    match = re.search(r"(?i)за\s+(\d{4})\s*[,.]?\s*([А-ЯЁа-яё]+)", text)
    if match:
        field["period"] = "%s %s" % (match.group(2).capitalize(), match.group(1))
    if not field["period"]:
        # форма ОЕИРЦ: «Расчетный период: Ноябрь 2026 г.»
        match = re.search(r"(?i)расч[её]тный\s+период\s*:?\s*([А-ЯЁа-яё]+)\s*(\d{4})", text)
        if match:
            field["period"] = "%s %s" % (match.group(1).capitalize(), match.group(2))

    match = re.search(r"(?i)лицевой\s*сч[её]т[^\d]{0,20}(\d{8,20})", text)
    if match:
        field["account"] = match.group(1)

    match = re.search(r"(?i)адрес\s+помещения\s*:?\s*([^\n]{5,120})", text)
    if match:
        field["address"] = match.group(1).strip(" ,.")

    match = re.search(r"(?i)площадь\s+помещения\s*:?\s*(" + NUMBER + r")", text)
    if match:
        field["area_room"] = _number(match.group(1))

    match = re.search(r"(?i)проживающих\s*:?\s*(\d{1,2})", text)
    if match:
        field["residents"] = int(match.group(1))

    match = re.search(r"(?i)отапливаемая\s+жилая\s+площадь[^\d]{0,20}(" + NUMBER + r")", text)
    if match:
        field["area_house"] = _number(match.group(1))

    match = re.search(r"(?i)всего\s+начислено[^\d]{0,25}(" + NUMBER + r")", text)
    if match:
        field["charged_total"] = _number(match.group(1))

    totals_found = re.findall(r"(?i)итого\s+к\s+оплате[^\d]{0,25}(" + NUMBER + r")", text)
    if not totals_found:
        totals_found = re.findall(r"(?i)(?:к\s+оплате\s+за\s+период|к\s+оплате\s+за)"
                                    r"[^\d]{0,25}(" + NUMBER + r")", text)
    if not totals_found:
        totals_found = re.findall(r"(?i)к\s+оплате[^\d]{0,25}(" + NUMBER + r")", text)
    if totals_found:
        field["payable_total"] = _number(totals_found[0])

    match = re.search(r"(?i)задолженность[^\d]{0,25}(" + NUMBER + r")", text)
    if match:
        field["debt"] = _number(match.group(1))

    match = re.search(r"(?i)аванс[^\d]{0,25}(" + NUMBER + r")", text)
    if match:
        field["advance"] = _number(match.group(1))

    match = re.search(r"(?i)поступившей\s+оплаты[^\d]{0,20}(" + NUMBER + r")", text)
    if match:
        field["last_payment"] = _number(match.group(1))

    match = re.search(r"(?i)последн\w*\s+оплат\w*\s*:?\s*(\d{2}[.\-/]\d{2}[.\-/]\d{2,4})", text)
    if match:
        field["date_paid"] = match.group(1)

    field["services"] = _services(text)
    field["checks"] = check_receipt(field)
    return field


def _normalize(text):
    """Поправить типичные ошибки распознавания в единицах измерения и цифрах."""
    replacements = {
        "TKan": "Гкал", "TKaл": "Гкал", "ТКап": "Гкал", "TKan": "Гкал", "ГКan": "Гкал",
        "M3": "м3", "МЗ": "м3", "мЗ": "м3", "M³": "м3",
        "KowHomep": "Номер", "Kopp.": "Корр.", "Tir": "Пт", "Пт": "Пт",
    }
    total = text
    for old, new in replacements.items():
        total = total.replace(old, new)
    return total


def _services(text):
    """Строки услуг: единица измерения + числа; сумма — та, что повторяется в строке.

    Почему так: в печатной форме сумма попадает в несколько колонок (начислено, всего,
    к оплате), поэтому она повторяется, а объём и тариф — один раз. Затем проверяем,
    что объём × тариф = сумма; если не сходится — помечаем «не проверено».

    Границы применимости (важно для записки):
      * правило «повторяющееся число = сумма» верно для типовых печатных форм, где сумма
        стоит в нескольких колонках; на нетиповой форме услуга может остаться без суммы;
      * тариф, напечатанный один раз на раздел, берётся из прошлой строки ТОЙ ЖЕ единицы
        измерения (Гкал и м3 не смешиваются), и это помечается полем «тариф_из_прошлой»;
      * если пара «объём × тариф» не находится, услуга показывается как «не проверено»,
        а не как проверенная.
    """
    text = _normalize(text)
    services = []
    last_tariffs = {}          # тариф по каждой единице измерения — отдельно
    for line in text.splitlines():
        unit = next((unit for unit in UNITS if unit in line), None)
        if not unit:
            continue
        kind = UNIT_KIND.get(unit, unit)
        numbers = _all_numbers(line)
        values = [value for start_2, end_2, value, as_item in numbers]
        if len(values) < 2:
            continue
        # 1. сумма — величина, которая повторяется (округлённо до копеек) больше одного раза
        rounded = [round(value, 2) for value in values if value > 0]
        repeated = [value for value in set(rounded)
                         if rounded.count(value) >= 2]
        amount = max(repeated) if repeated else max(rounded or [None])
        if amount is None:
            continue
        # 2. ищем пару «объём × тариф», которая даёт эту сумму (это и есть проверка)
        volume, tariff, verified = None, None, False
        from_previous = False
        candidates = [value for value in values
                     if 0 < value < 100000 and round(value, 2) != round(amount, 2)]
        # объём всегда меньше тарифа: из пары берём меньшее как объём, большее как тариф
        for number, first in enumerate(candidates):
            for second in candidates[number + 1:]:
                if abs(first * second - amount) <= 0.02:
                    volume, tariff, verified = min(first, second), max(first, second), True
                    break
            if verified:
                break
        if not verified:
            # тариф могли напечатать один раз на весь раздел — берём тариф прошлой строки
            volumes = [value for value in candidates if value < 1000]
            volume = volumes[0] if volumes else None
            previous = last_tariffs.get(kind)
            if volume and previous and abs(volume * previous - amount) <= 0.02:
                tariff, verified, from_previous = previous, True, True
            else:
                tariffs = [value for value in candidates if value > 10]
                tariff = tariffs[0] if tariffs else previous
                from_previous = bool(tariff and tariff == previous)
        if tariff:
            last_tariffs[kind] = tariff
        services.append({"unit": unit, "volume": volume, "tariff": tariff, "amount": amount,
                       "verified": verified, "tariff_from_previous": from_previous,
                       "line": line.strip()[:120]})
    # убираем строки-двойники (одна услуга попала дважды из-за переноса)
    unique, seen = [], set()
    for service in services:
        key = (service["unit"], round(service["amount"], 2))
        if key in seen:
            continue
        seen.add(key)
        unique.append(service)
    return unique


def check_receipt(field):
    """Арифметика квитанции: строки услуг и итог. Возвращает словарь проверок."""
    checks = {}
    services = field.get("services") or []
    verified_items = [service for service in services if service.get("verified")]
    checks["services_found"] = len(services)
    checks["services_consistent"] = len(verified_items)
    services_total = round(sum(service["amount"] for service in services), 2)
    checks["services_total"] = services_total
    total = field.get("payable_total") or field.get("charged_total")
    checks["document_total"] = total
    if total is not None and services:
        difference = round(services_total - total, 2)
        checks["difference"] = difference
        checks["total_consistent"] = abs(difference) <= 0.02
    else:
        checks["difference"] = None
        checks["total_consistent"] = None
    return checks


def services_table(field):
    """Строки для экрана: услуга, объём, тариф, сумма, сошлось ли."""
    lines = []
    for service in field.get("services") or []:
        lines.append({"Единица": service.get("unit", ""),
                       "Объём": service.get("volume"),
                       "Тариф, ₽": service.get("tariff"),
                       "Сумма, ₽": service.get("amount"),
                       "Объём × тариф сходится": "да" if service.get("verified") else "нет"})
    return lines


if __name__ == "__main__":
    import sys                               # noqa: PLC0415

    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    import recognition                       # noqa: PLC0415

    FILE_PATH = sys.argv[1] if len(sys.argv) > 1 else ""
    if not FILE_PATH or not os.path.exists(FILE_PATH):
        print("Нужен путь к фото или скану квитанции:")
        print("   python receipt.py \"путь\\к\\квитанции.jpg\"")
        raise SystemExit(0)
    text, angle = recognition.read_page_best(FILE_PATH)
    print("поворот:", angle, "| знаков:", len(text))
    parsed = parse_receipt(text)
    for key in ("period", "area_room", "residents", "area_house",
                 "charged_total", "payable_total", "debt", "advance"):
        print("   %-22s %s" % (key, parsed[key]))
    print("   лицевой счёт (маска)     %s" % mask(parsed["account"]))
    print("   адрес (начало)           %s" % (str(parsed["address"])[:28] + "…"))
    print("\nуслуги:")
    for service in parsed["services"]:
        print("   %-8s объём %-10s тариф %-10s сумма %-10s сходится: %s"
              % (service["unit"], service["volume"], service["tariff"], service["amount"],
                 "да" if service["verified"] else "нет"))
    print("\nпроверки:", parsed["checks"])
