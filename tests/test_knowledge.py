# -*- coding: utf-8 -*-
"""Поиск по базе знаний: находит нужное и молчит на пустом запросе."""
from pathlib import Path

from streamlit.testing.v1 import AppTest

import core

ROOT = Path(__file__).resolve().parents[1]


def test_search_finds_expected_clause(monkeypatch):
    monkeypatch.setattr(core, "engine_live", lambda *args, **kwargs: False)
    records = core.load_base()
    result = core.search_base("Как часто проверяют дымовые и вентиляционные каналы?",
                              records, engine="http://127.0.0.1:9")
    assert result
    assert any("вентиляц" in item["text"].lower() for item in result)
    assert result[0]["document"].startswith("Правила № 410")
    assert any(item["document"].startswith("ПП РФ № 290") for item in result)


def test_empty_query_has_no_false_hits(monkeypatch):
    monkeypatch.setattr(core, "engine_live", lambda *args, **kwargs: False)
    records = core.load_base()
    assert core.search_base("", records, engine="http://127.0.0.1:9") == []
    assert core.search_base("   ", records, engine="http://127.0.0.1:9") == []


def _fake_answer(extra_title="Температура в квартире",
                 extra_keywords="температура, квартира"):
    calls = []

    def fake(system, user, **kwargs):
        calls.append((system, user))
        if "короткий заголовок" in system:
            return extra_title
        if "ключевых слов" in system:
            return extra_keywords
        return ("В жилых помещениях температура не ниже установленной нормы.\n"
                "Источник: ПП РФ № 354, приложение № 1, раздел VI, п. 15")

    return calls, fake


def test_answer_uses_three_separate_prompts(monkeypatch):
    monkeypatch.setattr(core, "engine_live", lambda *args, **kwargs: False)
    calls, fake = _fake_answer()
    monkeypatch.setattr(core, "ask_model", fake)
    result = core.answer_by_laws("Какая минимальная температура воздуха должна быть в квартире?")
    assert len(calls) == 3
    assert "короткий заголовок" in calls[1][0]
    assert "ключевых слов" in calls[2][0]
    assert result["short_title"]["text"] == "Температура в квартире"
    assert result["keywords"]["text"] == "температура, квартира"
    assert result["source_ok"] is True
    assert result["answer"].startswith("В жилых помещениях")


def test_extra_prompts_cannot_add_new_numbers(monkeypatch):
    monkeypatch.setattr(core, "engine_live", lambda *args, **kwargs: False)
    calls, fake = _fake_answer("Температура 24", "температура, 24")
    monkeypatch.setattr(core, "ask_model", fake)
    result = core.answer_by_laws("Какая минимальная температура воздуха должна быть в квартире?")
    assert len(calls) == 3
    assert result["short_title"]["text"] == ""
    assert "новые числа" in result["short_title"]["error"]
    assert result["keywords"]["text"] == ""
    assert "новые числа" in result["keywords"]["error"]
    assert result["source_ok"] is True


def test_mixed_script_title_is_repaired(monkeypatch):
    monkeypatch.setattr(core, "engine_live", lambda *args, **kwargs: False)
    _calls, fake = _fake_answer("Минимальная темперatura в квартире", "температура, квартира")
    monkeypatch.setattr(core, "ask_model", fake)
    result = core.answer_by_laws("Какая минимальная температура воздуха должна быть в квартире?")
    assert result["short_title"]["text"] == "Минимальная температура в квартире"


def test_negative_title_is_hidden(monkeypatch):
    monkeypatch.setattr(core, "engine_live", lambda *args, **kwargs: False)
    _calls, fake = _fake_answer("Некорректная информация в ответе", "температура, квартира")
    monkeypatch.setattr(core, "ask_model", fake)
    result = core.answer_by_laws("Какая минимальная температура воздуха должна быть в квартире?")
    assert result["short_title"]["text"] == ""
    assert "оценку" in result["short_title"]["error"]


def test_law_page_shows_both_formulations(monkeypatch):
    monkeypatch.setattr(core, "engine_live", lambda *args, **kwargs: True)
    monkeypatch.setattr(core, "search_base", lambda *args, **kwargs: [{
        "document": "ПП РФ № 354",
        "clause": "приложение № 1, раздел VI, п. 15",
        "text": "Температура в жилых помещениях — не ниже +18 °C.",
    }])
    _calls, fake = _fake_answer()
    monkeypatch.setattr(core, "ask_model", fake)
    test = AppTest.from_file(str(ROOT / "app.py"), default_timeout=180)
    test.query_params["page"] = "laws"
    test.run()
    test.text_input[0].set_value(
        "Какая минимальная температура воздуха должна быть в квартире?").run()
    next(item for item in test.button if item.label == "Спросить").click().run()
    assert not test.exception, [str(item) for item in test.exception]
    text = "\n".join(item.value for item in test.markdown)
    assert "Короткий заголовок" in text
    assert "Ключевые слова" in text
