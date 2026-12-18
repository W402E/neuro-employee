"""Большая схема работы приложения (лист A1): разделы, легенда, файлы."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import scheme_poster  # noqa: E402


def test_poster_has_all_sections_and_legend():
    svg = scheme_poster.poster_svg()
    for word in ("Схема работы приложения", "1. Streamlit-интерфейс",
                 "2. Поток «Документ»", "3. Поток «Законы»",
                 "4. Расчёт, сверка квитанции", "5. Возможности по страницам",
                 "Легенда модулей", "Всё на компьютере", "Коды верны?",
                 "Ollama доступна?", "Расхождение"):
        assert word in svg, word
    assert svg.count("<polygon") >= 9
    assert "viewBox=\"0 0 2384 1684\"" in svg


def test_poster_has_no_external_resources():
    svg = scheme_poster.poster_svg()
    clean = svg.replace('xmlns="http://www.w3.org/2000/svg"', "")
    assert "http://" not in clean and "https://" not in clean
    assert "<script" not in svg.lower()


def test_poster_builds_pdf(tmp_path):
    svg_file, pdf_file = scheme_poster.build_files(tmp_path)
    assert svg_file.exists() and pdf_file.exists()
    assert pdf_file.read_bytes()[:4] == b"%PDF"
