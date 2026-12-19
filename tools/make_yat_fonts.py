# -*- coding: utf-8 -*-
"""Сделать копии фирменных шрифтов с буквой «ѣ».

Оригиналы не меняются. В каждом шрифте берётся буква «ь» и к ней добавляется
перекладина; для контурного варианта перекладина делается полой, как остальные
линии. Затем новые TTF-файлы встраиваются в два HTML-файла заставки.

Запуск из папки проекта:
    .venv\\Scripts\\python.exe tools\\make_yat_fonts.py
"""
from __future__ import annotations

import base64
import re
import sys
from pathlib import Path

from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parents[1]
FONTS_DIR = ROOT.parent
DESIGN_DIR = ROOT / "design"

# шрифт-источник -> (новый файл, низ перекладины, верх, полость)
SPECS = {
    "Нейросотрудник.ttf": ("Нейросотрудник-Ять.ttf", 300, 385, None),
    "Нейросотрудник-Контур.ttf": ("Нейросотрудник-Контур-Ять.ttf", 300, 385,
                                  (35, 335, 359, 350)),
    "Нейросотрудник-Микро.ttf": ("Нейросотрудник-Микро-Ять.ttf", 310, 395, None),
}

DESIGN_FILES = ("титул-заставка-2.html", "титул.html")
FONT_FAMILIES = {
    "NSRegular": "Нейросотрудник-Ять.ttf",
    "NSContour": "Нейросотрудник-Контур-Ять.ttf",
}


def add_rect(pen, x1, y1, x2, y2, clockwise=True):
    """Добавить прямоугольный контур; внешний — по часовой, полость — против."""
    if clockwise:
        points = [(x1, y1), (x1, y2), (x2, y2), (x2, y1)]
    else:
        points = [(x1, y1), (x2, y1), (x2, y2), (x1, y2)]
    pen.moveTo(points[0])
    for point in points[1:]:
        pen.lineTo(point)
    pen.closePath()


def add_yat(source: Path, target: Path, y1: int, y2: int, hole):
    """Сохранить копию шрифта с глифом U+0463, собранным из «ь» и перекладины."""
    font = TTFont(source)
    old_name = font.getBestCmap()[ord("ь")]
    new_name = "uni0463"

    glyph_set = font.getGlyphSet()
    pen = TTGlyphPen(glyph_set)
    glyph_set[old_name].draw(pen)
    add_rect(pen, 0, y1, 394, y2, clockwise=True)
    if hole:
        hx1, hy1, hx2, hy2 = hole
        add_rect(pen, hx1, hy1, hx2, hy2, clockwise=False)

    font["glyf"][new_name] = pen.glyph()
    if new_name not in font.getGlyphOrder():
        font.setGlyphOrder(font.getGlyphOrder() + [new_name])
    font["hmtx"].metrics[new_name] = font["hmtx"].metrics[old_name]
    for table in font["cmap"].tables:
        if table.isUnicode():
            table.cmap[0x0463] = new_name
    font.save(target)


def make_fonts() -> list[Path]:
    created = []
    for original, (target_name, y1, y2, hole) in SPECS.items():
        target = FONTS_DIR / target_name
        add_yat(FONTS_DIR / original, target, y1, y2, hole)
        created.append(target)
    return created


def _replace_font(text: str, family: str, payload: str) -> str:
    pattern = re.compile(
        r"(@font-face\s*\{\s*font-family:\s*'%s';\s*"
        r"src:\s*url\('data:font/ttf;base64,)[A-Za-z0-9+/=]+('\))"
        % re.escape(family),
        flags=re.DOTALL,
    )
    replaced, count = pattern.subn(lambda match: match.group(1) + payload + match.group(2),
                                   text, count=1)
    if count != 1:
        raise SystemExit("В файле не найден @font-face %s" % family)
    return replaced


def embed_design() -> list[Path]:
    """Встроить новые TTF в HTML-заставки вместо старых base64-строк."""
    changed = []
    for name in DESIGN_FILES:
        path = DESIGN_DIR / name
        text = path.read_text(encoding="utf-8")
        for family, font_name in FONT_FAMILIES.items():
            data = (FONTS_DIR / font_name).read_bytes()
            text = _replace_font(text, family, base64.b64encode(data).decode("ascii"))
        path.write_text(text, encoding="utf-8")
        changed.append(path)
    return changed


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    created = make_fonts()
    for path in created:
        font = TTFont(path)
        if 0x0463 not in font.getBestCmap():
            raise SystemExit("В %s нет буквы ѣ" % path)
        print("шрифт:", path)
    for path in embed_design():
        print("заставка:", path)


if __name__ == "__main__":
    main()
