# -*- coding: utf-8 -*-
"""Целая страница: разбор JSON/строк и сверка с эталоном."""
import json

from tools import vision_wholepage as whole


def _reference():
    return [
        {"field": "Заголовок", "value": "Дневник"},
        {"field": "ПОЛЕ", "value": "100/60"},
        {"field": "ПОЛЕ", "value": "110/70"},
        {"field": "ПОЛЕ", "value": "50"},
        {"field": "ПОЛЕ", "value": "60"},
        {"field": "ПОЛЕ", "value": "120/80"},
        {"field": "ПОЛЕ", "value": "130/90"},
        {"field": "ПОЛЕ", "value": "70"},
        {"field": "ПОЛЕ", "value": "80"},
    ]


def _json_rows():
    return [
        {"date": "01.12", "morning_ad": "100/60", "morning_hr": "50",
         "evening_ad": "120/80", "evening_hr": "70"},
        {"date": "02.12", "morning_ad": "110/70", "morning_hr": "60",
         "evening_ad": "130/90", "evening_hr": "80"},
    ]


def test_reference_groups_are_four_runs():
    groups = whole.reference_groups(_reference())
    assert len(groups["morning_ad"]) == 2
    assert len(groups["morning_hr"]) == 2
    assert len(groups["evening_ad"]) == 2
    assert len(groups["evening_hr"]) == 2


def test_parse_json_accepts_russian_keys_and_ignores_date_numbers():
    text = ('```json\n[{"дата": "01.12", "утро_ад": "100/60", '
            '"утро_чсс": "50", "вечер_ад": "120/80", "вечер_чсс": "70"}]\n```')
    rows = whole.parse_json_rows(text)
    assert rows == [["100/60", "50", "120/80", "70"]]


def test_parse_lines_accepts_pipe_date_and_header():
    text = ("Утро | Вечер\n"
            "01.12.2026 | 100/60 | 50 | 120/80 | 70\n"
            "02.12.2026 | 110/70 | 60 | 130/90 | 80\n")
    rows = whole.parse_lines(text)
    assert rows == [["100/60", "50", "120/80", "70"],
                    ["110/70", "60", "130/90", "80"]]


def test_reference_groups_sort_by_page_geometry():
    rows = [
        {"value": "1/2", "rect": {"x": 0, "y": 0.2, "w": 1, "h": 0.1}, "orientation": 0},
        {"value": "3/4", "rect": {"x": 0, "y": 0.1, "w": 1, "h": 0.1}, "orientation": 0},
        {"value": "5", "rect": {"x": 0, "y": 0.2, "w": 1, "h": 0.1}, "orientation": 0},
        {"value": "6", "rect": {"x": 0, "y": 0.1, "w": 1, "h": 0.1}, "orientation": 0},
        {"value": "7/8", "rect": {"x": 0, "y": 0.2, "w": 1, "h": 0.1}, "orientation": 0},
        {"value": "9/10", "rect": {"x": 0, "y": 0.1, "w": 1, "h": 0.1}, "orientation": 0},
        {"value": "11", "rect": {"x": 0, "y": 0.2, "w": 1, "h": 0.1}, "orientation": 0},
        {"value": "12", "rect": {"x": 0, "y": 0.1, "w": 1, "h": 0.1}, "orientation": 0},
    ]
    groups = whole.reference_groups(rows)
    assert groups["morning_ad"] == ["3/4", "1/2"]
    assert groups["morning_hr"] == ["6", "5"]
    assert groups["evening_ad"] == ["9/10", "7/8"]
    assert groups["evening_hr"] == ["12", "11"]


def test_parse_lines_drops_empty_date_column():
    rows = whole.parse_lines("\t100/60\t50\t120/80\t70\n")
    assert rows == [["100/60", "50", "120/80", "70"]]


def test_parse_lines_accepts_space_separated_numbers():
    rows = whole.parse_lines("100/60 50 120/80 70\n110/70 60 130/90 80\n")
    assert rows == [["100/60", "50", "120/80", "70"],
                    ["110/70", "60", "130/90", "80"]]


def test_score_json_perfect_and_one_digit_error():
    perfect = whole.score(_reference(), json.dumps(_json_rows()), "json")
    assert perfect["fully_correct_rows"] == 8
    assert perfect["unique_matched"] == 9
    assert perfect["precision"] == 1.0

    wrong = whole.score(_reference(),
        '[{"morning_ad":"101/60","morning_hr":"50",'
        '"evening_ad":"120/80","evening_hr":"70"},'
        '{"morning_ad":"110/70","morning_hr":"60",'
        '"evening_ad":"130/90","evening_hr":"80"}]', "json")
    assert wrong["fully_correct_rows"] == 7
    assert wrong["unique_matched"] == 8
    assert wrong["precision"] == 0.8888888888888888


def test_score_lines_perfect():
    result = whole.score(_reference(),
                         "100/60 | 50 | 120/80 | 70\n"
                         "110/70 | 60 | 130/90 | 80\n", "lines")
    assert result["fully_correct_rows"] == 8
    assert result["precision"] == 1.0


def test_score_marks_unparsed_output():
    result = whole.score(_reference(), "не видно", "json")
    assert result["parse_ok"] is False
    assert result["fully_correct_rows"] == 0
    assert result["precision"] is None
