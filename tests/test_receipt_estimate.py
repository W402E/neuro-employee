# -*- coding: utf-8 -*-
"""Квитанция по адресу: выбор тарифа, формулы и нормативы (7.15)."""
from datetime import date

import receipt_estimate as estimate


def _record(service, unit, value, provider="Поставщик", start="2026-10-01",
            end="2026-12-31", component=None):
    record = {
        "region": "Тула",
        "service": service,
        "unit": unit,
        "value": value,
        "source_url": "https://tarif.tularegion.ru/act",
        "source_date": "01.12.2025 № 1",
        "effective_from": start,
        "effective_to": end,
        "checked_at": "2026-12-21",
        "provider": provider,
    }
    if component:
        record["component"] = component
    return record


def test_groups_filter_region_and_period():
    records = [
        _record("холодная вода", "руб./м³", 40.0, provider="Старый",
                start="2026-01-01", end="2026-09-30"),
        _record("холодная вода", "руб./м³", 50.14, provider="Новый"),
    ]
    december = estimate.tariff_groups(records, "Тула", "холодная вода",
                                      date(2026, 12, 1))
    assert len(december) == 1
    assert december[0]["provider"] == "Новый"
    september = estimate.tariff_groups(
        records, "Тула", "холодная вода", date(2026, 9, 1))
    assert len(september) == 1
    assert september[0]["provider"] == "Старый"


def test_hot_water_groups_both_components():
    records = [
        _record("горячая вода", "руб./м³", 50.14, component="вода"),
        _record("горячая вода", "руб./Гкал", 3918.69, component="тепло"),
    ]
    groups = estimate.tariff_groups(records, "Тула", "горячая вода",
                                    date(2026, 12, 1))
    assert len(groups) == 1
    assert set(groups[0]["components"]) == {"вода", "тепло"}
    assert "вода:" in groups[0]["label"]
    assert "тепло:" in groups[0]["label"]


def test_calculate_meter_norm_and_area():
    records = [
        _record("холодная вода", "руб./м³", 50.14),
        _record("взнос на капитальный ремонт", "руб./кв.м в месяц", 15.89),
    ]
    cold = estimate.tariff_groups(records, "Тула", "холодная вода",
                                  date(2026, 12, 1))[0]
    metered = estimate.calculate_receipt(
        "Тула", date(2026, 12, 1), 40, 2,
        [{"service": "холодная вода", "group": cold, "mode": "meter",
          "values": {"": 3.5}}], records=records)
    assert metered["rows"][0]["amount"] == 175.49
    assert metered["total"] == 175.49

    norm = estimate.calculate_receipt(
        "Тула", date(2026, 12, 1), 40, 2,
        [{"service": "холодная вода", "group": cold, "mode": "norm",
          "values": {"": 4.0}}], records=records)
    assert norm["rows"][0]["volume"] == 8.0
    assert norm["rows"][0]["amount"] == 401.12

    cap = estimate.tariff_groups(records, "Тула",
                                 "взнос на капитальный ремонт",
                                 date(2026, 12, 1))[0]
    area = estimate.calculate_receipt(
        "Тула", date(2026, 12, 1), 40, 2,
        [{"service": "взнос на капитальный ремонт", "group": cap,
          "mode": "area", "values": {}}], records=records)
    assert area["rows"][0]["volume"] == 40.0
    assert area["rows"][0]["amount"] == 635.6


def test_live_registry_has_tula_and_moscow_groups():
    records = estimate.load_records()
    for city in ("Тула", "Москва"):
        groups = estimate.tariff_groups(records, city, "холодная вода",
                                        date(2026, 12, 1))
        assert groups
    cap = estimate.tariff_groups(records, "Тула",
                                 "взнос на капитальный ремонт",
                                 date(2026, 12, 1))
    assert cap
    assert any("дома" in group["label"] for group in cap)
    hot = estimate.tariff_groups(records, "Москва", "горячая вода",
                                 date(2026, 12, 1))
    assert hot and set(hot[0]["components"]) == {"вода", "тепло"}


def test_tariffs_are_empty_outside_registry_period():
    records = estimate.load_records()
    assert estimate.tariff_groups(records, "Тула", "холодная вода",
                                  date(2027, 1, 1)) == []
