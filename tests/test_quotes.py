# -*- coding: utf-8 -*-
"""Цитаты базы: 24 из 24 и падение при подмене текста."""
import json
from pathlib import Path

import check_base


def test_all_quotes_exact():
    result = check_base.verify()
    assert result["total"] == 24
    assert result["exact"] == 24
    assert not result["mismatches"]


def test_tampered_quote_is_not_exact(tmp_path):
    source = Path(check_base.BASE_PATH)
    data = json.loads(source.read_text(encoding="utf-8"))
    data["records"][0]["text"] += " (подмена для проверки)"
    broken = tmp_path / "base_broken.json"
    broken.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")

    result = check_base.verify(str(broken))
    assert result["exact"] == result["total"] - 1
    assert len(result["mismatches"]) == 1
    assert "не найдена дословно" in result["mismatches"][0]["reason"]
