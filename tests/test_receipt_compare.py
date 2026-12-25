# -*- coding: utf-8 -*-
"""Две квитанции: сравнение объёма, тарифа и суммы (7.16)."""
import receipt_compare as compare


def _postal(name, unit, volume, tariff, amount):
    return {"name": name, "unit": unit, "volume": volume,
            "tariff": tariff, "amount": amount}


def _ours(name, service, unit, volume, tariff, amount, component=""):
    return {"name": name, "service": service, "component": component,
            "unit": unit, "volume": volume, "tariff": tariff, "amount": amount}


def test_exact_match_ignores_unit_spelling():
    postal = [_postal("Холодная вода", "м3", 3.5, 50.14, 175.49)]
    ours = [_ours("Холодная вода", "холодная вода", "м³", 3.5, 50.14, 175.49)]
    result = compare.compare(postal, ours)
    assert result["counts"]["совпадает"] == 1
    assert result["rows"][0]["status"] == compare.MATCH
    assert result["total_status"] == compare.MATCH
    assert result["total_difference"] == 0.0


def test_amount_and_tariff_mismatch_are_discrepancies():
    postal = [_postal("Холодная вода", "м3", 3.5, 49.0, 171.5)]
    ours = [_ours("Холодная вода", "холодная вода", "м³", 3.5, 50.14, 175.49)]
    result = compare.compare(postal, ours)
    assert result["rows"][0]["status"] == compare.DIFF
    assert "тариф" in result["rows"][0]["detail"]
    assert "сумма" in result["rows"][0]["detail"]
    assert result["total_status"] == compare.DIFF


def test_missing_side_and_missing_tariff():
    postal = [_postal("Холодная вода", "м3", 3.5, 50.14, 175.49)]
    ours = [
        _ours("Холодная вода", "холодная вода", "м³", 3.5, 50.14, 175.49),
        _ours("ТКО", "ТКО", "м³", 1.0, 883.28, 883.28),
    ]
    result = compare.compare(postal, ours)
    labels = {row["service"]: row for row in result["rows"]}
    assert labels["ТКО"]["status"] == compare.DIFF
    assert "только в расчётной" in labels["ТКО"]["detail"]

    no_tariff = [_postal("Отопление", "Гкал", 1.0, None, 3000.0)]
    other = [_ours("Отопление", "отопление", "Гкал", 1.0, 3000.0, 3000.0)]
    checked = compare.compare(no_tariff, other)
    assert checked["rows"][0]["status"] == compare.CHECK
    assert "тариф: нет данных" in checked["rows"][0]["detail"]


def test_hot_water_components_match_and_table_has_status():
    postal = [
        _postal("Горячая вода", "м3", 3.5, 50.14, 175.49),
        _postal("Горячая вода", "Гкал", 0.2, 3918.69, 783.74),
    ]
    ours = [
        _ours("Горячая вода — вода", "горячая вода", "м³", 3.5, 50.14, 175.49,
              component="вода"),
        _ours("Горячая вода — тепло", "горячая вода", "Гкал", 0.2, 3918.69,
              783.74, component="тепло"),
    ]
    result = compare.compare(postal, ours)
    assert result["counts"]["совпадает"] == 2
    assert result["counts"]["расхождение"] == 0
    assert result["total_status"] == compare.MATCH
    table = compare.table_rows(result)
    assert len(table) == 2
    assert "Статус" in table[0]
    assert table[0]["Статус"] == compare.MATCH
