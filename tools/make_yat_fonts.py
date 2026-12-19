# -*- coding: utf-8 -*-
"""Сделать копии всех пяти фирменных шрифтов с буквой «ѣ» из assets/yat.svg.

Оригиналы не меняются. Глиф строится из SVG, который нарисовал пользователь:
контуры переносятся в систему координат шрифта, масштабируются под высоту
строчной буквы и ставятся на ту же строку, что и «ь». Затем копии Regular и
Contour встраиваются в две HTML-заставки.

Запуск из папки проекта:
    .venv\\Scripts\\python.exe tools\\make_yat_fonts.py
"""
from __future__ import annotations

import base64
import hashlib
import re
import sys
from pathlib import Path

from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.cu2quPen import Cu2QuPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.svgLib.path import parse_path
from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parents[1]
FONTS_DIR = ROOT.parent
SVG_PATH = ROOT / "assets" / "yat.svg"
DESIGN_DIR = ROOT / "design"

# исходный шрифт -> файл-копия
FONT_FILES = {
    "Нейросотрудник.ttf": "Нейросотрудник-Ять.ttf",
    "Нейросотрудник-Контур.ttf": "Нейросотрудник-Контур-Ять.ttf",
    "Нейросотрудник-Микро.ttf": "Нейросотрудник-Микро-Ять.ttf",
    "Нейросотрудник-Сетка.ttf": "Нейросотрудник-Сетка-Ять.ttf",
    "Нейросотрудник-Контур-Заливка.ttf": "Нейросотрудник-Контур-Заливка-Ять.ttf",
}

DESIGN_FILES = ("титул-заставка-2.html", "титул.html")
FONT_FAMILIES = {
    "NSRegular": "Нейросотрудник-Ять.ttf",
    "NSContour": "Нейросотрудник-Контур-Ять.ttf",
}

# Метрики буквы «ь» в этих шрифтах: ink-box (10, 9, 404, 520), advance 448.
TARGET_LEFT = 10
TARGET_BOTTOM = 9
TARGET_TOP = 520
RIGHT_BEARING = 44
YAT_CODEPOINT = 0x0463
YAT_NAME = "uni0463"


def svg_paths() -> list[str]:
    text = SVG_PATH.read_text(encoding="utf-8")
    paths = re.findall(r'<path[^>]*\bd="([^"]+)"', text, flags=re.DOTALL)
    if not paths:
        raise SystemExit("В %s не найдены пути SVG" % SVG_PATH)
    return paths


def stroke_bounds(paths: list[str]) -> tuple[float, float, float, float]:
    boxes = []
    for data in paths:
        pen = BoundsPen(None)
        parse_path(data, pen)
        if pen.bounds:
            boxes.append(pen.bounds)
    if not boxes:
        raise SystemExit("В SVG нет контуров")
    return (min(b[0] for b in boxes), min(b[1] for b in boxes),
            max(b[2] for b in boxes), max(b[3] for b in boxes))


def glyph_factory(font: TTFont, paths: list[str], box):
    x_min, y_min, x_max, y_max = box
    scale = (TARGET_TOP - TARGET_BOTTOM) / (y_max - y_min)
    tx = TARGET_LEFT - x_min * scale
    ty = TARGET_BOTTOM - y_min * scale
    width = (x_max - x_min) * scale
    advance = round(TARGET_LEFT + width + RIGHT_BEARING)

    pen = TTGlyphPen(font.getGlyphSet())
    quad = Cu2QuPen(pen, 1.0, reverse_direction=True)
    transform = TransformPen(quad, (scale, 0, 0, scale, tx, ty))
    for data in paths:
        parse_path(data, transform)
    return pen.glyph(), advance, (scale, tx, ty)


def add_yat(source: Path, target: Path, paths: list[str], box) -> tuple[int, float]:
    font = TTFont(source)
    glyph, advance, transform = glyph_factory(font, paths, box)
    font["glyf"][YAT_NAME] = glyph
    if YAT_NAME not in font.getGlyphOrder():
        font.setGlyphOrder(font.getGlyphOrder() + [YAT_NAME])
    font["hmtx"].metrics[YAT_NAME] = (advance, TARGET_LEFT)
    for table in font["cmap"].tables:
        if table.isUnicode():
            table.cmap[YAT_CODEPOINT] = YAT_NAME
    font.save(target)
    return advance, transform[0]


def _digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def make_fonts() -> list[Path]:
    original = {name: _digest(FONTS_DIR / name) for name in FONT_FILES}
    paths = svg_paths()
    box = stroke_bounds(paths)
    created = []
    print("SVG-контур: x %.2f..%.2f, y %.2f..%.2f" % (box[0], box[2], box[1], box[3]))
    for source_name, target_name in FONT_FILES.items():
        target = FONTS_DIR / target_name
        advance, scale = add_yat(FONTS_DIR / source_name, target, paths, box)
        created.append(target)
        print("копия: %s; масштаб %.4f; advance %d" % (target_name, scale, advance))
    for name, digest in original.items():
        if _digest(FONTS_DIR / name) != digest:
            raise SystemExit("Оригинал изменился: %s" % name)
    print("оригиналы не изменились:", len(original))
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
        raise SystemExit("Не найден @font-face %s" % family)
    return replaced


def embed_design() -> list[Path]:
    changed = []
    for name in DESIGN_FILES:
        path = DESIGN_DIR / name
        text = path.read_text(encoding="utf-8")
        for family, font_name in FONT_FAMILIES.items():
            payload = base64.b64encode((FONTS_DIR / font_name).read_bytes()).decode("ascii")
            text = _replace_font(text, family, payload)
        path.write_text(text, encoding="utf-8")
        changed.append(path)
    return changed


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    created = make_fonts()
    for path in created:
        font = TTFont(path)
        if YAT_CODEPOINT not in font.getBestCmap():
            raise SystemExit("В %s нет буквы ѣ" % path)
        print("шрифт:", path)
    for path in embed_design():
        print("заставка:", path)


if __name__ == "__main__":
    main()
