"""Проверки подробной графической схемы работы приложения."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import scheme  # noqa: E402


def test_scheme_has_blocks_and_decisions():
    html = scheme.scheme_html()
    for word in ("Титульный лист", "Streamlit", "Документ", "Законы",
                 "Расчёт за месяц", "Сверка квитанции", "Заявление",
                 "Управляющая компания", "Тарифы", "Сокращения",
                 "О приложении", "Карта сайта", "Правила (код)",
                 "qwen2.5:3b", "Конструктор", "правило решает",
                 "компьютере"):
        assert word in html, word
    assert html.count("<polygon") >= 8
    assert html.count("<marker") >= 4


def test_scheme_has_no_external_resources():
    html = scheme.scheme_html()
    clean = html.replace('xmlns="http://www.w3.org/2000/svg"', "")
    assert "http://" not in clean and "https://" not in clean
    assert "<script" not in html.lower()


def test_map_page_shows_scheme():
    from streamlit.testing.v1 import AppTest

    test = AppTest.from_file(str(ROOT / "app.py"), default_timeout=180)
    test.query_params["page"] = "map"
    test.run()
    assert not test.exception, [str(item) for item in test.exception]
    text = "\n".join(str(item.value) for item in test.markdown)
    assert "Как работает приложение" in text
    assert "дерево страниц" in text
