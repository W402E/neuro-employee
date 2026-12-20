# -*- coding: utf-8 -*-
"""Адвокат квитанции, этап 7.6 «а»: классификация, строки без единиц, арифметика и HTML."""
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
    result = ra.analyze(text)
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
