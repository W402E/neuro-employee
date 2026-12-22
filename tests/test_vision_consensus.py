# -*- coding: utf-8 -*-
"""Сверка двух видящих моделей по сохранённым ответам: только код, без вызовов."""
import json
from pathlib import Path

import pytest

from tools.vision_consensus import compute


def _row(value):
    return {"value": value, "rect": {"x": 0, "y": 0, "w": 1, "h": 1},
            "orientation": 0}


def _answer(folder, variant, row, text):
    path = folder / ("vlm_%s_row_%02d.json" % (variant, row))
    path.write_text(json.dumps({"status": "ok" if text else "empty",
                                "text": text, "model": "test"}),
                    encoding="utf-8")


def test_consensus_rule_and_metrics(tmp_path):
    reference = [
        _row("1"), _row("2"), _row("4"), _row("6"), _row("не видно"), _row("8"),
    ]
    run = tmp_path / "run"
    run.mkdir()
    _answer(run, "a", 1, "1")
    _answer(run, "b", 1, "1")
    _answer(run, "a", 2, "3")
    _answer(run, "b", 2, "3")
    _answer(run, "a", 3, "4")
    _answer(run, "b", 3, "5")
    _answer(run, "a", 4, "")
    _answer(run, "b", 4, "")
    _answer(run, "a", 5, "7")
    _answer(run, "b", 5, "7")
    _answer(run, "a", 6, "8")
    _answer(run, "b", 6, "")
    result = compute(reference, run_dir=run, variant_a="a", variant_b="b")
    assert result["rows"] == 6
    assert result["numeric_rows"] == 5
    assert result["not_scored_rows"] == 1
    assert result["confirmed_rows"] == 2
    assert result["correct_confirmed_rows"] == 1
    assert result["false_confirm_rows"] == 1
    assert result["check_rows"] == 3
    assert result["confirmed_ids"] == [1, 2]
    assert result["correct_ids"] == [1]
    assert result["false_confirm_ids"] == [2]
    assert result["check_ids"] == [3, 4, 6]
    assert result["coverage"] == pytest.approx(0.4)
    assert result["precision_confirmed"] == pytest.approx(0.5)
    assert result["strict_correct_rate"] == pytest.approx(0.2)
    assert result["unique"]["reference"] == 5
    assert result["unique"]["observed"] == 2
    assert result["unique"]["matched"] == 1
    assert result["row_records"][4]["status"] == "not_scored"


def test_consensus_marks_missing_raw_as_check(tmp_path):
    reference = [_row("1")]
    result = compute(reference, run_dir=tmp_path, variant_a="a", variant_b="b")
    assert result["check_rows"] == 1
    assert result["row_records"][0]["a_status"] == "missing"
    assert result["row_records"][0]["b_status"] == "missing"


def test_consensus_tool_does_not_call_models():
    source = (Path(__file__).resolve().parents[1] / "tools"
              / "vision_consensus.py").read_text(encoding="utf-8")
    assert "import vision" not in source
    assert "read_crop" not in source
    assert "ollama" not in source.lower()
