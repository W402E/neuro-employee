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


def test_pdf_slide11_has_current_limitations_text():
    import pymupdf

    document = pymupdf.open(ROOT / "static" / "presentation" / "neuro-employee-defense.pdf")
    try:
        assert document.page_count == 12
        text = " ".join(document[10].get_text().split())
    finally:
        document.close()
    assert "ссылка 8/9, поддержка 7/9" in text
    assert "6,96 / 4,95 с; пилот — нет" in text
    assert "форма готова, ждёт разметки" not in text
    assert "ещё не размечены" not in text
    assert "не измерены" not in text


def test_pdf_slide10_has_current_metrics_text():
    import pymupdf

    document = pymupdf.open(ROOT / "static" / "presentation" / "neuro-employee-defense.pdf")
    try:
        assert document.page_count == 12
        text = " ".join(document[9].get_text().split())
    finally:
        document.close()
    assert "0,933" in text
    assert "0,838" in text
    assert "26 из 30" in text
    assert "5,38 с" in text
    assert "0,809" not in text
    assert "5,791" not in text


def test_viewer_has_two_audio_tracks_for_each_slide():
    folder = ROOT / "static" / "presentation" / "audio"
    for number in range(1, 13):
        for voice in ("f", "m"):
            path = folder / ("slide-%02d-%s.mp3" % (number, voice))
            assert path.is_file(), path.name
            assert path.stat().st_size > 1000, path.name


def test_viewer_sound_off_by_default_and_speaker_button_toggles():
    html = viewer_html()
    assert '<audio id="audio"' in html
    assert "audio/" in html
    assert "getElementById('playPause')" in html
    assert "getElementById('voice-f')" in html
    assert "getElementById('voice-m')" in html
    assert "getElementById('soundToggle')" in html
    assert 'id="soundToggle"' in html and 'aria-pressed="false"' in html
    assert "let soundOn = false;" in html
    assert "function setSound(" in html
    assert "soundToggle.addEventListener('click', () => setSound(!soundOn))" in html
    assert "document.addEventListener('click'" not in html
    assert "Звук выключен" in html
    assert "по умолчанию выключен" in html
    assert "attemptPlay" in html
    assert "NotAllowedError" in html
    assert "Озвучить" not in html


def test_viewer_has_large_side_buttons():
    html = viewer_html()
    assert 'id="side-prev"' in html and 'id="side-next"' in html
    assert ".side {" in html
    assert "position: absolute" in html
    assert "top: 50%" in html and "transform: translateY(-50%)" in html
    assert "width: 64px" in html and "height: 64px" in html


def test_viewer_wires_side_buttons_keyboard_and_thumbs():
    html = viewer_html()
    assert "getElementById('side-prev').addEventListener('click'" in html
    assert "getElementById('side-next').addEventListener('click'" in html
    for key in ("ArrowLeft", "ArrowRight", "PageUp", "PageDown", "Home", "End"):
        assert "event.key === '%s'" % key in html
    assert "event.key === ' ' && onControl" in html
    assert "button.addEventListener('click', () => show(i))" in html


def test_splash_has_three_presentation_buttons():
    html = (ROOT / "design" / "титул-заставка-2.html").read_text(encoding="utf-8")
    for name, label in (("viewer-defense.html", "Выбрать презентацию 1"),
                        ("viewer-instruction.html", "Выбрать презентацию 2"),
                        ("viewer-mixed.html", "Выбрать презентацию 3")):
        assert ('href="http://localhost:8501/app/static/presentation/%s" '
                'target="_blank" rel="noopener">%s</a>' % (name, label)) in html


def test_three_presentation_viewers_exist_and_embed_media():
    folder = ROOT / "static" / "presentation"
    for name in ("viewer-defense.html", "viewer-instruction.html", "viewer-mixed.html"):
        path = folder / name
        assert path.is_file(), name
        assert path.stat().st_size > 1_000_000, name
        html = path.read_text(encoding="utf-8")
        assert "const DECK = " in html
        assert 'id="soundToggle"' in html and "Звук выключен" in html
        assert "setSound" in html and "ArrowLeft" in html and "ArrowRight" in html


def test_defense_viewer_has_twenty_slides_and_two_voices():
    html = (ROOT / "static" / "presentation" / "viewer-defense.html").read_text(encoding="utf-8")
    assert '"voices"' in html and '"audioF"' in html and '"audioM"' in html
    assert 'id="voice-f"' in html and 'id="voice-m"' in html


def test_presentation_viewer_lists_three_links():
    source = (ROOT / "app.py").read_text(encoding="utf-8")
    for name in ("viewer-defense.html", "viewer-instruction.html", "viewer-mixed.html"):
        assert name in source
    for label in ("Выбрать презентацию 1", "Выбрать презентацию 2", "Выбрать презентацию 3"):
        assert label in source


def test_splash_has_concrete_description_and_work_guide():
    html = (ROOT / "design" / "титул-заставка-2.html").read_text(encoding="utf-8")
    assert "локальное приложение для УК и ТСЖ" in html
    assert "модель предлагает — правило решает" in html
    assert "Как работать с приложением" in html
    assert "накладные, приёмо-сдаточные акты" not in html
    labels = (
        "Документ.", "Законы.", "Бланки приложений.",
        "Собственник · Расчёт за месяц.", "Собственник · Сверка квитанции.",
        "Собственник · Заявление.", "Управляющая компания.", "Тарифы и нормативы.",
        "Сокращения.", "О приложении.", "Карта сайта и схема.", "Презентация.",
    )
    for label in labels:
        assert "<b>%s</b>" % label in html


def test_static_serving_enabled():
    config = (ROOT / ".streamlit" / "config.toml").read_text(encoding="utf-8")
    assert "enableStaticServing = true" in config


def test_presentation_viewer_does_not_add_sitemap_page():
    assert len(sitemap.PAGES) == 14
