"""Статический просмотрщик защитной презентации и заставка."""

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import sitemap  # noqa: E402


def viewer_html():
    return (ROOT / "static" / "presentation" / "viewer.html").read_text(encoding="utf-8")


def test_viewer_has_all_slides():
    html = viewer_html()
    assert "__SLIDES__" not in html and "__COUNT__" not in html
    match = re.search(r"const slides = (\[.*?\]);", html, flags=re.DOTALL)
    assert match, "в viewer.html нет списка слайдов"
    slides = json.loads(match.group(1))
    assert len(slides) == 12
    for name in slides:
        assert (ROOT / "static" / "presentation" / name).is_file(), name
        assert (ROOT / "static" / "presentation" / name).stat().st_size > 1000, name


def test_viewer_assets_include_pdf():
    folder = ROOT / "static" / "presentation"
    assert (folder / "viewer.html").is_file()
    assert (folder / "neuro-employee-defense.pdf").is_file()


def test_splash_presentation_button_opens_viewer():
    html = (ROOT / "design" / "титул-заставка-2.html").read_text(encoding="utf-8")
    assert ('href="http://localhost:8501/app/static/presentation/viewer.html" '
            'target="_blank" rel="noopener">Презентация</a>') in html


def test_static_serving_enabled():
    config = (ROOT / ".streamlit" / "config.toml").read_text(encoding="utf-8")
    assert "enableStaticServing = true" in config


def test_presentation_viewer_does_not_add_sitemap_page():
    assert len(sitemap.PAGES) == 14
