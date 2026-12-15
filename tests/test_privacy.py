# -*- coding: utf-8 -*-
"""Маскирование ПДн: значения скрываются, структура остаётся."""
import core


def test_mark_values_marks_pii():
    marked = core.mark_values([
        {"field": "ИНН", "value": "7707083893", "page": 1, "line": 1},
        {"field": "СНИЛС", "value": "112-233-445 95", "page": 1, "line": 2},
        {"field": "адрес", "value": "ул. Ленина, д. 5", "page": 1, "line": 3},
    ])
    assert marked[0]["kind"] == "пдн"
    assert marked[1]["kind"] == "пдн"
    assert marked[2]["kind"] == "пдн"


def test_mask_is_irreversible_in_output():
    fields = core.mark_values([
        {"field": "ИНН", "value": "7707083893", "page": 1, "line": 1},
        {"field": "СНИЛС", "value": "112-233-445 95", "page": 1, "line": 2},
        {"field": "пароль Wi-Fi", "value": "Ked6qAvyr8", "page": 1, "line": 3},
    ])
    text = core.build_act_text(fields, "квитанция", masks=("пдн", "секрет", "ключ", "оплата"))
    assert "7707083893" not in text
    assert "112-233-445 95" not in text
    assert "Ked6qAvyr8" not in text
    assert "ИНН" in text and "СНИЛС" in text
    assert "стр." in text and "строка" in text


def test_mask_leaves_hint_not_value():
    masked = core.mask_value("7707083893", "пдн")
    assert masked != "7707083893"
    assert "7707083893" not in masked
    assert core.mask_value("Ked6qAvyr8", "секрет") == "••••"
