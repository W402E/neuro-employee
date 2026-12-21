# -*- coding: utf-8 -*-
"""Адвокат квитанции, этап 7.6 «а»: классификация, строки без единиц, арифметика и HTML."""
import json

import receipt_advocate as ra


def test_classifies_services_and_marks_ambiguous():
    assert ra.classify_text("Холодная вода") == "коммунальные"
    assert ra.classify_text("Электроэнергия") == "коммунальные"
    assert ra.classify_text("Мусор") == "коммунальные"
    assert ra.classify_text("Содержание жилого помещения") == "содержание жилья"
    assert ra.classify_text("Капитальный ремонт") == "капремонт"
    assert ra.classify_text("Домофон") == "доп. услуги"
    assert ra.classify_text("Добровольный сбор") == "добровольные сборы"
    assert ra.classify_text("Неизвестная услуга") == ra.UNKNOWN
    assert ra.classify_text("Содержание и капитальный ремонт") == ra.UNKNOWN


def test_lines_without_units_are_included():
    text = ("Содержание жилого помещения 2 000,00\n"
            "Капитальный ремонт 500,00\n"
            "Итого к оплате: 2 500,00")
    result = ra.analyze(text)
    rows = result["rows"]
    assert [row["category"] for row in rows] == ["содержание жилья", "капремонт"]
    assert [row["amount"] for row in rows] == [2000.0, 500.0]
    assert all(row["arithmetic"]["status"] == "not_checked" for row in rows)
    assert result["checks"]["total"]["status"] == "ok"
    assert result["checks"]["unknown"] == 0


def test_tolerance_is_two_kopecks():
    good = ra.analyze("Холодная вода 3.5 м3 40.00 140.02")
    assert good["rows"][0]["arithmetic"]["status"] == "ok"
    bad = ra.analyze("Холодная вода 3.5 м3 40.00 140.03")
    assert bad["rows"][0]["arithmetic"]["status"] == "check"
    assert bad["rows"][0]["arithmetic"]["label"] == "нужна проверка"


def test_sum_of_rows_against_total():
    text = ("Холодная вода 3.5 м3 40.00 140.00\n"
            "Содержание жилого помещения 2 000,00\n"
            "Итого к оплате: 2 140,00")
    result = ra.analyze(text)
    assert result["checks"]["total"]["status"] == "ok"
    broken = ra.analyze(text.replace("2 140,00", "2 139,97"))
    assert broken["checks"]["total"]["status"] == "check"
    assert broken["checks"]["total"]["label"] == "нужна проверка"


def test_duplicates_are_marked_and_tariff_is_not_checked():
    text = ("Холодная вода 3.5 м3 40.00 140.00\n"
            "Холодная вода 3.5 м3 40.00 140.00\n"
            "Итого к оплате: 280,00")
    result = ra.analyze(text, tariffs=[])
    assert result["checks"]["duplicates"] == 1
    assert result["rows"][1]["duplicate"] is True
    assert result["checks"]["total"]["status"] == "ok"
    assert result["checks"]["tariff"] == ra.TARIFF_NOTE
    html = ra.render_html(result)
    assert "тариф не проверен" in html
    assert "не совпал" not in html


def test_html_escapes_data_and_has_tooltips():
    text = "Содержание <script>alert</script> 100,00\nИтого к оплате: 100,00"
    result = ra.analyze(text)
    html = ra.render_html(result)
    assert "<script>alert</script>" not in html
    assert "&lt;script&gt;alert&lt;/script&gt;" in html
    assert 'title="' in html
    for word in ("Услуга", "Категория", "Ед. изм.", "Объём", "Тариф", "Начислено",
                 "Перерасчёт/льгота", "Итого", "Проверка"):
        assert word in html


def test_manual_handwritten_line_is_marked():
    manual = ra.manual_row("Добровольный сбор", 150)
    text = "Холодная вода 3.5 м3 40.00 140.00\nИтого к оплате: 290,00"
    result = ra.analyze(text, manual_rows=[manual])
    assert result["checks"]["manual"] == 1
    assert result["rows"][-1]["source"] == "ручная строка"
    assert result["rows"][-1]["category"] == "добровольные сборы"
    assert result["checks"]["total"]["status"] == "ok"
    assert "ручная строка" in ra.render_html(result)


def test_no_rows_has_clear_message():
    result = ra.analyze("")
    assert result["rows"] == []
    assert "Строки квитанции не найдены" in ra.render_html(result)


def _tariff_record(value, start="2026-10-01", end="2026-12-31",
                   source="https://tarif.tularegion.ru/about/documents/?SECTION=17559"):
    return {
        "region": "Тула",
        "service": "холодная вода",
        "unit": "руб./м³",
        "value": value,
        "source_url": source,
        "source_date": "16.12.2025 № 46/1",
        "effective_from": start,
        "effective_to": end,
        "checked_at": "2026-12-21",
        "provider": "АО «Тулагорводоканал»",
    }


def test_tariff_confirmed_mismatch_and_not_checked():
    records = [_tariff_record(45.32, "2026-01-01", "2026-09-30"),
               _tariff_record(50.14)]
    text = ("Расчетный период: Ноябрь 2026 г.\n"
            "Холодная вода 3.5 м3 50.14 175.49\n"
            "Итого к оплате: 175,49")
    result = ra.analyze(text, tariffs=records)
    row = result["rows"][0]
    assert row["tariff_check"]["label"] == ra.TARIFF_CONFIRMED
    assert row["tariff_check"]["matched"]["value"] == 50.14
    assert result["checks"]["tariff_confirmed"] == 1
    assert "тариф подтверждён" in ra.render_html(result)

    broken = ra.analyze(text.replace("50.14", "45.32").replace("175,49", "158,62"),
                        tariffs=records)
    assert broken["rows"][0]["tariff_check"]["label"] == ra.TARIFF_MISMATCH
    assert broken["checks"]["tariff_mismatch"] == 1

    # В январе действовал другой тариф: та же цифра тогда была верной.
    january = ra.check_tariff("Холодная вода", "м3", 45.32, records,
                              period="Январь 2026")
    assert january["label"] == ra.TARIFF_CONFIRMED
    november = ra.check_tariff("Холодная вода", "м3", 45.32, records,
                               period="Ноябрь 2026")
    assert november["label"] == ra.TARIFF_MISMATCH

    no_data = ra.analyze(text, tariffs=[])
    assert no_data["rows"][0]["tariff_check"]["label"] == ra.TARIFF_NOT_CHECKED
    assert "тариф не проверен" in ra.render_html(no_data)


def test_tariff_registry_rejects_unofficial_source(tmp_path):
    good = _tariff_record(50.14)
    bad = dict(good, source_url="https://example.com/tariff")
    without_date = dict(good)
    without_date.pop("checked_at")
    path = tmp_path / "registry.json"
    path.write_text(json.dumps({"records": [good, bad, without_date]},
                               ensure_ascii=False), encoding="utf-8")
    records = ra.load_tariff_registry(path)
    assert len(records) == 1
    assert records[0]["value"] == 50.14

    text = ("Расчетный период: Ноябрь 2026 г.\n"
            "Холодная вода 3.5 м3 50.14 175.49\n"
            "Итого к оплате: 175,49")
    result = ra.analyze(text, tariffs=[bad])
    assert result["rows"][0]["tariff_check"]["label"] == ra.TARIFF_NOT_CHECKED
    assert "не совпал" not in ra.render_html(result)


def test_live_registry_has_official_sources_and_both_regions():
    records = ra.load_tariff_registry()
    assert len(records) >= 20
    for record in records:
        assert all(str(record.get(field) or "").strip()
                   for field in ra.REQUIRED_TARIFF_FIELDS)
        assert ra._official_source(record["source_url"])
    assert any(item["region"] == "Тула" and item["service"] == "холодная вода"
               and item["value"] == 50.14 for item in records)
    assert any(item["region"] == "Москва" and item["service"] == "электроэнергия"
               and item["value"] == 8.9 for item in records)
    assert any(item["region"] == "Москва"
               and item["service"] == "взнос на капитальный ремонт"
               and item["value"] == 32.63 for item in records)


def test_tariff_is_checked_against_live_registry():
    text = ("Расчетный период: Ноябрь 2026 г.\n"
            "Холодная вода 3.5 м3 50.14 175.49\n"
            "Итого к оплате: 175,49")
    result = ra.analyze(text)
    assert result["rows"][0]["tariff_check"]["label"] == ra.TARIFF_CONFIRMED


def test_no_basis_only_with_quotes_in_knowledge_base():
    base = ra.load_base_records()
    result = ra.analyze("Добровольный сбор 150,00", tariffs=[], base_records=base)
    row = result["rows"][0]
    assert row["category"] == "добровольные сборы"
    assert row["basis"]["label"] == "нет основания"
    assert "ЖК РФ ст. 154" in row["basis"]["clause"]
    assert result["checks"]["no_basis"] == 1
    assert "нет основания" in ra.render_html(result)

    without_base = ra.analyze("Добровольный сбор 150,00", tariffs=[],
                              base_records=[])
    assert without_base["rows"][0]["basis"]["label"] == "нужна проверка"
    assert without_base["checks"]["no_basis"] == 0

    unknown = ra.analyze("Неизвестная услуга м3 1.00 10.00 10.00",
                         tariffs=[], base_records=base)
    assert unknown["rows"][0]["category"] == ra.UNKNOWN
    assert unknown["rows"][0]["basis"]["label"] == "нужна проверка"
    optional = ra.analyze("Домофон 50,00", tariffs=[], base_records=base)
    assert optional["rows"][0]["basis"]["label"] == "нужна проверка"
