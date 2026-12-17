# -*- coding: utf-8 -*-
"""Сервисы: документ, правила и акт работают без Streamlit."""
from services import act_service, document_service, rules_service


def test_document_service_smoke():
    pages = [{"page": 1, "text": "Квитанция за ноябрь 2026\nИНН 0000000000\n"}]
    result = document_service.analyse_text(pages, "test.txt")
    assert result["type"]
    assert result["text"].startswith("Квитанция")
    assert "fields" in result and "checks" in result


def test_rules_service_checks_codes():
    found = rules_service.check_codes("ИНН 0000000000")
    assert found and found[0]["code"] == "ИНН"
    assert found[0]["verdict"].lower().endswith("верный")


def test_trace_rows_include_fields_and_codes():
    rows = document_service.trace_rows(
        [{"field": "ИНН", "value": "0000000000", "page": 1, "line": 2,
          "how": "правило"}],
        [{"code": "ИНН", "value": "0000000000", "verdict": "контрольный разряд верный",
          "reliable": True}],
        pages=[{"page": 1, "text": "Квитанция\nИНН 0000000000"}],
    )
    assert len(rows) == 2
    assert rows[0]["Поле"] == "ИНН"
    assert rows[0]["Фрагмент"] == "ИНН 0000000000"
    assert rows[0]["Правило"] == "правило"
    assert rows[1]["Итог"] == "контрольный разряд верный"


def test_additional_total_ignores_empty_names():
    rows = [
        {"Наименование": "Интернет", "Сумма, ₽": 500},
        {"Наименование": "", "Сумма, ₽": 999},
        {"Наименование": "Антенна", "Сумма, ₽": "120,5"},
    ]
    assert rules_service.additional_total(rows) == 620.5


def test_act_service_returns_text():
    text = act_service.build_act(
        [{"field": "ИНН", "value": "0000000000", "page": 1, "line": 1}],
        "doc.pdf")
    assert "АКТ ПРОВЕРКИ" in text
    assert "ИНН" in text
    assert "doc.pdf" in text
