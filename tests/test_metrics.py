# -*- coding: utf-8 -*-
"""Модульные проверки метрик: нормализация и счёт."""
from tools import metrics


def test_normalize_recipient_strips_form():
    assert metrics.normalize_value("recipient", "ООО «Демо-Сервис»") == "демо-сервис"
    assert metrics.normalize_value("recipient", "Демо-Сервис") == "демо-сервис"


def test_normalize_total():
    assert metrics.normalize_value("total", "2 494,71") == "2494.71"
    assert metrics.normalize_value("total", 2494.71) == "2494.71"
    assert metrics.normalize_value("total", "2 494,71 ₽") == "2494.71"


def test_normalize_period():
    assert metrics.normalize_value("period", "Ноябрь 2026 г.") == "ноябрь 2026"


def test_field_counts_and_summary():
    gt = {
        "inn": {"value": "0000000000"},
        "total": {"value": "2 494,71"},
        "address": {"value": "г. Примерск, ул. Тестовая, д. 1, кв. 2"},
    }
    pred = {"inn": "0000000000", "total": 2494.71, "recipient": "Лишний"}
    counts = metrics.field_counts(gt, pred)
    assert counts["inn"]["tp"] == 1
    assert counts["total"]["tp"] == 1
    assert counts["address"]["fn"] == 1
    assert counts["recipient"]["fp"] == 1
    summary = metrics.summarize_field_counts([counts])
    assert summary["counts"] == (2, 1, 1)
    assert sum(summary["micro"]) > 0


def test_code_metric_counts_false_positives_and_negatives():
    gt = {"codes": [{"code": "ИНН", "value": "0000000000", "valid": True},
                    {"code": "ОГРН", "value": "0000000000001", "valid": False}]}
    predicted = [
        {"code": "ИНН", "value": "0000000000", "verdict": "контрольный разряд верный"},
        {"code": "ОГРН", "value": "0000000000001", "verdict": "контрольный разряд верный"},
    ]
    assert metrics.evaluate_codes(gt, predicted) == (1, 0)
    assert metrics.verdict_is_valid({"verdict": "формат НЕ верный"}) is False


def test_percentile():
    assert metrics.percentile([1, 2, 3, 4], 0.5) == 2
    assert metrics.percentile([1, 2, 3, 4], 0.95) == 4


def test_latency_summary_handles_values_and_empty():
    from tools import measure_latency

    result = measure_latency.summary([1.0, 2.0, 3.0, 4.0])
    assert result["n"] == 4
    assert result["median"] == 2.5
    assert result["p95"] == 4.0
    empty = measure_latency.summary([])
    assert empty["n"] == 0 and empty["median"] is None


def test_latency_uses_exactly_thirty_measured_documents():
    from tools import measure_latency

    assert len(measure_latency.measured_documents()) == 30
