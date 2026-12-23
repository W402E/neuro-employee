# -*- coding: utf-8 -*-
"""Лидерборд: таблица из сводок, контекст, промпты, Tesseract и один запуск."""
import json
import os

import pytest

from tools import model_scoreboard as board


def _write(path, data, seconds=None):
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    if seconds is not None:
        os.utime(path, (seconds, seconds))
    return path


def _vlm(matched=3, reference=5, observed=4, exact=1):
    return {
        "rows": {"rows": 2},
        "unique": {"matched": matched, "reference": reference,
                   "observed": observed, "recall": matched / reference,
                   "precision": matched / observed},
    }


def _tess(matched=1, reference=5, observed=5, exact=0, rows=2):
    return {
        "rows": {"rows": rows},
        "unique": {"matched": matched, "reference": reference,
                   "observed": observed, "recall": matched / reference,
                   "precision": matched / observed, "exact": False},
        "exact_rows": {"tess": exact, "tess_digits": exact, "vlm": exact},
    }


def _summary(path, variant, *, context=False, model="gemma3:4b",
             matched=3, observed=4, exact=1, seconds=None, text="SECRET-VALUE"):
    data = {
        "rows": 2,
        "vlm": _vlm(matched=matched, observed=observed, exact=exact),
        "tess": _tess(),
        "tess_digits": _tess(matched=2, observed=3),
        "exact_rows": {"vlm": exact, "tess": 0, "tess_digits": 1},
        "vlm_median_seconds": 2.5,
        "row_records": [{"tess_seconds": 0.1, "text": text},
                        {"tess_seconds": 0.3, "text": text}],
        "sheet_context": context,
        "context": {"meaning": text} if context else None,
        "prompt": text,
        "variant": variant,
        "model": model,
    }
    return _write(path, data, seconds=seconds)


def _consensus(path, *, context=False, confirmed=1, correct=1,
               matched=4, observed=5, seconds=None):
    variant = "_context" if context else ""
    data = {
        "kind": "vision-consensus",
        "rows": 2,
        "numeric_rows": 2,
        "confirmed_rows": confirmed,
        "correct_confirmed_rows": correct,
        "false_confirm_rows": confirmed - correct,
        "unique": {"matched": matched, "reference": 5, "observed": observed,
                   "recall": matched / 5, "precision": matched / observed},
        "variant_a": "consensus_qwen" + variant,
        "variant_b": "consensus_gemma" + variant,
        "model_a": "qwen2.5vl:3b",
        "model_b": "gemma3:4b",
        "row_records": [{"text": "SECRET-VALUE"}],
    }
    return _write(path, data, seconds=seconds)


def _folder(tmp_path):
    run = tmp_path / "run"
    run.mkdir()
    for number in (1, 2):
        (run / ("tess_digits_margin_row_%02d.json" % number)).write_text(
            json.dumps({"seconds": 0.2 if number == 1 else 0.4}),
            encoding="utf-8")
    _summary(tmp_path / "summary_margin.json", "margin", model="qwen2.5vl:3b",
             matched=2, observed=4, exact=1, seconds=1_700_000_000)
    _summary(tmp_path / "summary_gemma3.json", "gemma3",
             matched=4, observed=5, exact=2, seconds=1_700_000_100)
    _summary(tmp_path / "summary_qwen_context.json", "qwen_context",
             context=True, model="qwen2.5vl:3b", matched=3, observed=4,
             exact=1, seconds=1_700_000_200)
    _summary(tmp_path / "summary_qwen3vl4b.json", "qwen3vl4b",
             model="qwen3-vl:4b", matched=3, observed=4,
             exact=2, seconds=1_700_000_250)
    _summary(tmp_path / "summary_qwen3vl4binstruct.json", "qwen3vl4binstruct",
             model="qwen3-vl:4b-instruct", matched=4, observed=4,
             exact=2, seconds=1_700_000_260)
    _consensus(tmp_path / "summary_consensus.json", context=False,
               confirmed=1, correct=1, matched=3, seconds=1_700_000_300)
    _consensus(tmp_path / "summary_consensus_nocontext_corrected.json",
               context=False, confirmed=2, correct=1, matched=4,
               seconds=1_700_000_400)
    _consensus(tmp_path / "summary_consensus_context.json", context=True,
               confirmed=2, correct=2, matched=4, seconds=1_700_000_500)


def test_collect_maps_prompts_models_context_and_deduplicates(tmp_path):
    _folder(tmp_path)
    rows = board.collect(tmp_path, photo="photo_06")
    models = {(row["model"], row["prompt"], row["context"]): row for row in rows}

    assert ("qwen2.5vl:3b", "P0", "нет") in models
    assert ("qwen2.5vl:3b", "P0", "да") in models
    assert ("gemma3:4b", "P0", "нет") in models
    assert ("qwen3-vl:4b", "P1", "нет") in models
    assert ("qwen3-vl:4b-instruct", "P1", "нет") in models
    assert ("консенсус", "P1+P2", "нет") in models
    assert ("консенсус", "P1+P2", "да") in models
    assert ("Tesseract PSM6", "—", "—") in models
    assert ("Tesseract цифры", "—", "—") in models

    # Более свежая исправленная сводка выигрывает у старой.
    assert models[("консенсус", "P1+P2", "нет")]["confirmed"] == 2
    assert models[("консенсус", "P1+P2", "нет")]["exact_rows"] == 1

    tesseract = models[("Tesseract PSM6", "—", "—")]
    assert tesseract["median_seconds"] == 0.2
    digits = models[("Tesseract цифры", "—", "—")]
    assert digits["median_seconds"] == pytest.approx(0.3)
    assert digits["exact_rows"] == 1


def test_render_has_columns_leaders_and_no_values(tmp_path):
    _folder(tmp_path)
    rows = board.collect(tmp_path, photo="photo_06")
    text = board.render(rows, photo="photo_06", as_of="22.12.2026")

    for title in ("Модель / инструмент", "Промпт", "Контекст", "Фото",
                  "Строк с числами", "Полнота", "Точность",
                  "Ошибок (1 − точность)", "Полностью верных строк",
                  "Уникальных чисел", "Медиана вызова", "Дата", "Примечание"):
        assert title in text
    assert "Tesseract PSM6" in text
    assert "Tesseract цифры" in text
    assert "P1+P2" in text
    assert "| консенсус | P1+P2 | да | photo_06 |" in text
    assert "**2 из 2**" in text
    assert "Лучшая точность среди одиночных моделей" in text
    assert "SECRET-VALUE" not in text
    assert "Поле" not in text


def test_manual_external_row_is_added_and_marked(tmp_path):
    _folder(tmp_path)
    manual = tmp_path / "manual.json"
    manual.write_text(json.dumps([{
        "model": "ocr2edit AI OCR, Германия", "kind": "external",
        "prompt": "—", "context": "—", "photo": "photo_06",
        "numeric_rows": 30, "exact_rows": 29, "recall": 0.9,
        "precision": 0.9, "unique_matched": 9, "unique_reference": 10,
        "date": "23.12.2026", "source": "МОНИТОР.txt (пользователь)",
        "note": "внешний сервис, данные не отправлялись",
    }], ensure_ascii=False), encoding="utf-8")
    rows = board.collect(tmp_path, photo="photo_06", manual=manual)
    external = [row for row in rows if row["kind"] == "external"]
    assert len(external) == 1
    assert external[0]["source"] == "МОНИТОР.txt (пользователь)"
    text = board.render(rows, photo="photo_06", as_of="23.12.2026")
    assert "| ocr2edit AI OCR, Германия | — | — | photo_06 |" in text
    assert "внешний сервис, данные не отправлялись" in text
    assert "Внешний ориентир" in text


def test_manual_local_row_is_counted_as_local(tmp_path):
    _folder(tmp_path)
    manual = tmp_path / "manual-local.json"
    manual.write_text(json.dumps([{
        "model": "qwen3-vl:4b", "kind": "single",
        "prompt": "P_LINES", "context": "да", "photo": "photo_06",
        "numeric_rows": 2, "exact_rows": 2, "recall": 0.9,
        "precision": 0.9, "unique_matched": 9, "unique_reference": 10,
        "date": "23.12.2026", "source": "summary_qwen3vl4b_page.json",
        "note": "целая страница",
    }], ensure_ascii=False), encoding="utf-8")
    rows = board.collect(tmp_path, photo="photo_06", manual=manual)
    assert any(row["source"] == "summary_qwen3vl4b_page.json" for row in rows)
    text = board.render(rows, photo="photo_06", as_of="23.12.2026")
    assert "| qwen3-vl:4b | P_LINES | да | photo_06 |" in text
    assert "Среди локальных строк" in text


def test_main_rebuilds_file_in_one_command(tmp_path):
    _folder(tmp_path)
    output = tmp_path / "leaderboard.md"
    result = board.main([
        "--source", str(tmp_path),
        "--output", str(output),
        "--photo", "photo_06",
        "--manual", "",
        "--as-of", "22.12.2026",
    ])
    assert result == 0
    text = output.read_text(encoding="utf-8")
    assert "Лидерборд распознавания — photo_06" in text
    assert "Собрано: 22.12.2026" in text
    assert "summary_margin.json" in text
    assert "summary_gemma3.json" in text


def test_gigachat_summary_gets_p1_and_note(tmp_path):
    path = _summary(tmp_path / "summary_gigachat.json", "gigachat", context=True,
                    model="GigaChat-3.5-432B-A28B", matched=4, observed=4, exact=2)
    data = json.loads(path.read_text(encoding="utf-8"))
    data["note"] = "GigaChat (РФ, облако) через шлюз MultiTool"
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    rows = board.collect(tmp_path, photo="photo_06")
    row = next(item for item in rows if item["model"] == "GigaChat-3.5-432B-A28B")
    assert row["prompt"] == "P1"
    assert row["context"] == "да"
    assert row["note"] == "GigaChat (РФ, облако) через шлюз MultiTool"
