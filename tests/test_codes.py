# -*- coding: utf-8 -*-
"""Коды: верные, неверные и границы."""
import pytest

import codes


@pytest.mark.parametrize("value, expected", [
    ("7707083893", True),
    ("7707083894", False),
    ("500100732259", True),
    ("500100732258", False),
    ("770708389", False),
    ("770708389300", False),
])
def test_inn(value, expected):
    assert codes.inn_valid(value) is expected


@pytest.mark.parametrize("value, expected", [
    ("112-233-445 95", True),
    ("11223344595", True),
    ("112-233-445 94", False),
    ("1122334459", False),
])
def test_snils(value, expected):
    assert codes.snils_valid(value) is expected


@pytest.mark.parametrize("value, expected", [
    ("1027700132195", True),
    ("1027700132196", False),
    ("304770000123453", True),
    ("304770000123456", False),
    ("30477000012345", False),
])
def test_ogrn_and_ogrnip(value, expected):
    assert codes.ogrn_valid(value) is expected


def test_kpp_and_bik():
    assert codes.kpp_valid("773601001") is True
    assert codes.kpp_valid("77360100") is False
    assert codes.bik_valid("044525225") is True
    assert codes.bik_valid("04452522") is False
    assert codes.bik_valid("054525225") is False


def test_okud_boundaries():
    assert codes.format_valid("ОКУД", "0310001") is True
    assert codes.format_valid("ОКУД", "310001") is False
    assert "Приходный кассовый ордер" in codes.okud_meaning("0310001")


def test_ogrnip_does_not_become_ogrn():
    found = codes.check_text("ОГРНИП 304770000123453")
    assert [item["code"] for item in found] == ["ОГРНИП"]
