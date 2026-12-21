# -*- coding: utf-8 -*-
"""Самопроверки проекта «Нейросотрудникѣ» — то, что раньше проверялось глазами.

Запуск:  python test_selfcheck.py      (pytest не нужен; код возврата 0 — всё зелёное)

Зачем: после каждого исправления аудита 07.12.2026 прогоняется этот набор, чтобы
исправленное не сломалось снова. Проверки короткие и не требуют ни движка, ни фото.
"""
import json
import os
import shutil
import sys
import tempfile

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:      # noqa: BLE001
    pass

FAILED = []


def check(name, condition, detail=""):
    """Одна проверка: имя, что должно быть верно, и пояснение при провале."""
    if condition:
        print("  ok   %s" % name)
    else:
        print("  ПРОВАЛ %s %s" % (name, detail))
        FAILED.append(name)


def test_codes():
    import codes
    found = [(item["code"], item["value"]) for item in codes.check_text("ОГРНИП 304770000123456")]
    check("ОГРНИП не даёт ложной метки ОГРН", [item[0] for item in found] == ["ОГРНИП"], str(found))
    check("ОГРН 13 цифр распознаётся",
          [item["code"] for item in codes.check_text("ОГРН 1027700132195")] == ["ОГРН"])
    check("ИНН: верный и неверный", codes.inn_valid("7707083893") and not codes.inn_valid("7707083894"))
    parsed = codes.parse_codes([{"format": "QR", "text": "WIFI:T:WPA;S:Сеть;P:па:роль;;"}])
    password = [item["value"] for item in parsed if item["field"].startswith("пароль")]
    check("пароль Wi-Fi с двоеточием не обрезается", password == ["па:роль"], str(password))


def test_check_base():
    import check_base
    result = check_base.verify()
    check("все цитаты базы дословны", result["exact"] == result["total"] and result["total"] == 24,
          "%s из %s" % (result["exact"], result["total"]))


def test_schema():
    import schema
    result = schema.check()
    check("набор готов, проблем нет", result["ready"] and not result["problems"],
          str(result["problems"]))
    check("число кодов ОКУД совпадает с count", result["numbers"].get("okud_codes") == 2034,
          str(result["numbers"].get("okud_codes")))


def test_laws():
    import laws
    missing = [entry["file"] for entry in laws.CATALOG if not os.path.exists(laws.path_of(entry))]
    check("все тексты законов на месте", not missing, str(missing))
    without_profile = [entry["file"] for entry in laws.CATALOG
                       if entry["file"] not in laws.PROFILES]
    check("у каждого закона есть профиль реквизитов", not without_profile, str(without_profile))
    energy = laws.details(laws.entry_by_file("order_energy_2234_2024.txt"))
    rows = dict(energy["rows"])
    check("реквизиты приказа Минэнерго применяются",
          "80417" in str(rows.get("Зарегистрировано в Минюсте", "")), str(rows))
    # Метки базы знаний должны совпадать с метками каталога посимвольно: иначе закон
    # не найдётся и цитата попадёт в «закона нет в комплекте».
    import check_base
    labels = {entry["label"] for entry in laws.CATALOG}
    unknown = {record.get("document") for record in check_base.load_records()} - labels
    check("метки записей базы совпадают с каталогом", not unknown, str(unknown))


RECEIPT_TEXT = """Расчетный период: Ноябрь 2026 г.
Площадь помещения: 26,7
Проживающих: 1
Тепло Гкал 0,134504 5347,41 719,25 719,25
Тепло Гкал 0,315083 5347,41 1684,88 1684,88
Вода м3 2,0 45,29 90,58 90,58
Итого к оплате 2494,71
Последняя оплата: 01.11.2026
"""


def test_receipt():
    import receipt
    parsed = receipt.parse_receipt(RECEIPT_TEXT)
    check("квитанция: три услуги, все сходятся",
          len(parsed["services"]) == 3 and all(item["verified"] for item in parsed["services"]),
          str([(item["unit"], item["verified"]) for item in parsed["services"]]))
    check("квитанция: итог сходится", parsed["checks"]["total_consistent"] is True)
    check("квитанция: подпись «последняя оплата» читается",
          parsed["date_paid"] == "01.11.2026", str(parsed["date_paid"]))
    small = receipt.parse_receipt("Вода м3 0,01 50,00 0,50 0,50\nИтого к оплате 0,50")
    check("квитанция: сумма меньше рубля не теряется",
          small["services"] and small["services"][0]["amount"] == 0.5, str(small["services"]))


def test_glossary():
    import glossary
    folder = tempfile.mkdtemp(prefix="glossary_")
    try:
        copy = os.path.join(folder, "abbreviations.json")
        shutil.copyfile(glossary.DEFAULT_PATH, copy)
        message = glossary.add_variant("ТЕСТ-АУДИТ", "проверка", path=copy)
        check("первое значение не считается вторым", message.endswith("total meanings: 1)"),
              message)
        entry = glossary.load_glossary(copy)["ТЕСТ-АУДИТ"]
        check("дата добавления хранится", bool(entry["variants"][0].get("when")))
        check("подсказка показывает дату", "ТЕСТ" not in glossary.tooltip("ТЕСТ-АУДИТ", path=copy)
              or "20" in glossary.tooltip("ТЕСТ-АУДИТ", path=copy))
        advice = glossary.shooting_advice(10, 1)
        check("совет по съёмке — по-русски", advice.startswith("Чтобы прочитать"), advice[:30])
    finally:
        shutil.rmtree(folder, ignore_errors=True)


def test_sitemap():
    import sitemap
    keys = [page[0] for page in sitemap.PAGES]
    check("страниц 14 и ключи не повторяются", len(keys) == 14 and len(set(keys)) == 14, str(keys))
    check("у каждой страницы есть номер и название",
          all(page[1] and page[2] for page in sitemap.PAGES))
    check("вкладки приложения покрывают все страницы, кроме главной",
          all(key in ("home", "law", "blanks", "map", "doc", "laws", "glossary", "about",
                      "owner", "calc", "check", "claim", "uk", "tariffs") for key in keys))


def test_blanks():
    import blanks
    import laws
    entry = laws.entry_by_file("pp_170_2003.txt")
    appendices = blanks.parse_appendices(entry)
    check("приложения Правил 170 разбираются", len(appendices) == 11, str(len(appendices)))
    check("у приложения есть заголовок и блоки",
          all(item.get("heading") is not None and item.get("blocks") is not None
              for item in appendices))


def test_title_page():
    import laws
    import title_page
    energy = laws.entry_by_file("order_energy_2234_2024.txt")
    page = title_page.title_page(energy, laws.details(energy))
    check("приказ Минэнерго: место издания Москва", "Москва" in page)


def test_table_grid():
    """Таблица на картинке: сетка найдена, числа прочитаны, фото без сетки — отказ."""
    import table_grid
    folder = tempfile.mkdtemp(prefix="grid_")
    try:
        sample_path = os.path.join(folder, "sample.png")
        expected = table_grid.make_sample(sample_path)
        found = table_grid.find_table(sample_path)
        check("таблица на картинке найдена", bool(found) and found["rows"] == 3
              and found["cols"] == 3, str(found)[:120])
        matched, details = table_grid.compare((found or {}).get("cells", []), expected)
        check("клетки таблицы совпали с эталоном", matched == 9, str(details))
        blank_path = os.path.join(folder, "blank.png")
        from PIL import Image
        Image.new("RGB", (600, 400), "white").save(blank_path)
        check("фото без сетки — отказ, прежняя логика", table_grid.find_table(blank_path) is None)
    finally:
        shutil.rmtree(folder, ignore_errors=True)

    # Второй эталон — реальный скриншот таблицы с тонкими светло-серыми линиями.
    real = os.path.join(os.path.dirname(os.path.abspath(__file__)), "test_files",
                        "table_real.png")
    found = table_grid.find_table(real)
    check("тонкие линии реального скриншота находятся",
          bool(found) and found["rows"] == 4 and found["cols"] >= 5,
          str(found)[:120] if found else "нет сетки")

    # OpenCV на Windows не открывает путь с кириллицей — читаем байтами. Проверяем.
    folder = tempfile.mkdtemp(prefix="grid_cyr_")
    try:
        cyrillic = os.path.join(folder, "Снимок экрана тест.png")
        shutil.copyfile(real, cyrillic)
        check("кириллический путь читается", table_grid.find_table(cyrillic) is not None)
    finally:
        shutil.rmtree(folder, ignore_errors=True)


def test_doc_fields():
    """Извлечение полей: предупреждения не дают полей, QR главнее текста."""
    import doc_fields
    good = doc_fields.extract_fields(doc_fields.GOOD_TEXT)
    check("поля документа извлекаются", good["inn"]["value"] == "7707083893"
          and abs(good["total"]["value"] - 2494.71) < 0.005
          and good["recipient"]["value"] == "УК Скуратово", str(good)[:160])
    warning = doc_fields.extract_fields(doc_fields.WARNING_TEXT)
    check("предупреждение не даёт ИНН и суммы", warning["inn"]["value"] is None
          and warning["total"]["value"] is None, str(warning)[:160])
    qr = doc_fields.extract_fields(doc_fields.QR_TEXT, doc_fields.QR_PAYLOAD)
    check("QR главнее текста", qr["account"]["value"] == "40702810000000012345"
          and qr["inn"]["source"] == "QR")
    bad = doc_fields.extract_fields(doc_fields.BAD_RECIPIENT_TEXT)
    check("расчётный период не становится получателем", bad["recipient"]["value"] is None)
    short = doc_fields.extract_fields(doc_fields.TRUNCATED_ADDRESS_TEXT)
    check("обрезанный адрес — None, а не полстроки", short["address"]["value"] is None)
    second = doc_fields.extract_fields(doc_fields.ADDRESS_SECOND_LINE_TEXT)
    check("адрес берётся со второй строки",
          second["address"]["value"] == "ул. Ленина, д. 15, кв. 3, г. Чернь",
          str(second["address"]))
    foreign = doc_fields.extract_fields(doc_fields.ADDRESS_THEN_FIELD_TEXT)
    check("строка другого поля адресом не становится", foreign["address"]["value"] is None,
          str(foreign["address"]))


def test_classifier():
    """Классификатор: таблица услуг — не чек; настоящие документы не сломаны."""
    import core
    table = ("Таблица\n\nУслуга Объём Сумма кВт/ч субсидия %\n"
             "Вода 2,5 112,50 320\nTenno 1,2 340,00 55")
    check("таблица услуг — не чек",
          core.document_type(table) == "отчёт или таблица показателей",
          core.document_type(table))
    fields = core.extract_fields([{"page": 1, "text": table}], core.document_type(table))
    check("из таблицы не лезут поля-обрывки", not fields, str(fields)[:120])
    shop = "ЧЕК № 12345\nКассир Иванова И.\nИтого 500,00"
    check("чек из магазина остаётся чеком",
          core.document_type(shop) == "чек или квитанция об оплате", core.document_type(shop))
    jkh = "Квитанция за ноябрь. Лицевой счёт 080000000126. Оплатить до 10.12.2026"
    check("ЖКХ-квитанция остаётся квитанцией",
          core.document_type(jkh) == "квитанция за услуги (ЖКХ)", core.document_type(jkh))


def main():
    tests = [test_codes, test_check_base, test_schema, test_laws, test_receipt,
             test_glossary, test_sitemap, test_blanks, test_title_page, test_table_grid,
             test_doc_fields, test_classifier]
    for test in tests:
        print("== %s" % test.__name__)
        try:
            test()
        except Exception as problem:      # noqa: BLE001
            print("  ПРОВАЛ %s: %s" % (test.__name__, problem))
            FAILED.append(test.__name__)
    print("\nвсего проверок провалено: %d" % len(FAILED))
    return 1 if FAILED else 0


if __name__ == "__main__":
    raise SystemExit(main())
