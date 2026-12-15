# -*- coding: utf-8 -*-
"""Поиск по базе знаний: находит нужное и молчит на пустом запросе."""
import core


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
