# -*- coding: utf-8 -*-
"""Собрать статический просмотрщик презентации.

Берёт `static/presentation/neuro-employee-defense.pdf`, делает 12 PNG-слайдов
(120 dpi) и собирает `viewer.html` из шаблона `design/presentation-viewer.html`.
Проверяет, что для каждого слайда есть `audio/slide-XX-f.mp3` и `-m.mp3`.
Новая страница Streamlit не создаётся: файлы раздаются через `static/`.

Запуск из папки проекта:
    .venv\\Scripts\\python.exe tools\\build_presentation_viewer.py
"""
from __future__ import annotations

import json
from pathlib import Path

import pymupdf

ROOT = Path(__file__).resolve().parents[1]
PDF = ROOT / "static" / "presentation" / "neuro-employee-defense.pdf"
OUT = ROOT / "static" / "presentation"
TEMPLATE = ROOT / "design" / "presentation-viewer.html"


def build() -> list[Path]:
    if not PDF.is_file():
        raise SystemExit("Не найден PDF презентации: %s" % PDF)
    doc = pymupdf.open(PDF)
    if not doc.page_count:
        raise SystemExit("В PDF нет страниц")
    OUT.mkdir(parents=True, exist_ok=True)
    for old in OUT.glob("slide-*.png"):
        old.unlink()
    slides = []
    for number, page in enumerate(doc, 1):
        name = "slide-%02d.png" % number
        page.get_pixmap(dpi=120, alpha=False).save(OUT / name)
        slides.append(name)
    missing_audio = []
    for number in range(1, len(slides) + 1):
        for voice in ("f", "m"):
            audio = OUT / "audio" / ("slide-%02d-%s.mp3" % (number, voice))
            if not audio.is_file() or audio.stat().st_size < 1000:
                missing_audio.append(audio.name)
    if missing_audio:
        raise SystemExit("Нет аудио для просмотрщика: " + ", ".join(missing_audio))
    template = TEMPLATE.read_text(encoding="utf-8")
    template = template.replace("__SLIDES__", json.dumps(slides, ensure_ascii=False))
    template = template.replace("__COUNT__", str(len(slides)))
    (OUT / "viewer.html").write_text(template, encoding="utf-8")
    return [OUT / name for name in slides] + [OUT / "viewer.html"]


if __name__ == "__main__":
    created = build()
    print("слайдов:", sum(1 for path in created if path.suffix == ".png"))
    print("viewer:", OUT / "viewer.html")
