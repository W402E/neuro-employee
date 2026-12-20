# -*- coding: utf-8 -*-
"""Сборка защитной презентации «Нейросотрудникѣ».

Двенадцать слайдов, тёмный фон, бирюзовые и жёлтые акценты. Заметки докладчика
берутся из docs/presentation-plan.md по порядку — план остаётся источником текста.
Название продукта набирается фирменным шрифтом и вставляется картинкой: так оно
выглядит одинаково на компьютере, где шрифт не установлен.

Запуск из папки проекта:
    .venv\\Scripts\\python.exe tools\\build_presentation.py
"""
import io
import re
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parents[1]
PLAN = ROOT / "docs" / "presentation-plan.md"
OUT = ROOT / "docs" / "presentation" / "neuro-employee-defense.pptx"
FONT_DIR = ROOT.parent
BRAND = "Нейросотрудникѣ"
BRAND_FONT = FONT_DIR / "Нейросотрудник-Ять.ttf"
BRAND_MICRO_FONT = FONT_DIR / "Нейросотрудник-Микро-Ять.ttf"
BRAND_DPI = 300

BG = RGBColor(0x07, 0x11, 0x1F)
PANEL = RGBColor(0x0E, 0x1D, 0x30)
PANEL_2 = RGBColor(0x12, 0x26, 0x3D)
TEAL = RGBColor(0x2F, 0xD3, 0xA7)
TEAL_DIM = RGBColor(0x1B, 0x8F, 0x7A)
YELLOW = RGBColor(0xF5, 0xB8, 0x4B)
WHITE = RGBColor(0xF5, 0xF7, 0xFA)
PAPER = RGBColor(0xFF, 0xFF, 0xFF)
MUTED = RGBColor(0x9F, 0xB3, 0xC8)
SOFT = RGBColor(0xC7, 0xD3, 0xE1)
RED = RGBColor(0xF4, 0x6B, 0x6B)
BLUE = RGBColor(0x6C, 0xA8, 0xE0)

FONT = "Segoe UI"
FONT_TITLE = "Segoe UI Semibold"
FONT_MONO = "Consolas"


# ---------------------------------------------------------------------------
# Текст и заметки из плана
# ---------------------------------------------------------------------------


def plan_notes():
    """Вернуть заметки докладчика из плана в порядке слайдов."""
    text = PLAN.read_text(encoding="utf-8")
    blocks = re.split(r"^## Слайд \d+\..*?$", text, flags=re.MULTILINE)[1:]
    notes = []
    for block in blocks:
        match = re.search(r"\*\*Заметки \(около .*?секунд\):\*\*\n(.+?)(?=\n\*\*Доказательство|\Z)",
                          block, flags=re.DOTALL)
        if not match:
            raise SystemExit("В плане не найдены заметки докладчика")
        notes.append(" ".join(match.group(1).split()))
    if len(notes) != 12:
        raise SystemExit("Ожидалось 12 заметок, найдено %d" % len(notes))
    return notes


NOTES = plan_notes()


# ---------------------------------------------------------------------------
# Примитивы
# ---------------------------------------------------------------------------


def set_bg(slide, color=BG):
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = color


def no_line(shape):
    shape.line.fill.background()
    return shape


def rect(slide, x, y, w, h, fill, line=None, radius=False, width=0.02):
    shape = slide.shapes.add_shape(
        MSO_SHAPE.ROUNDED_RECTANGLE if radius else MSO_SHAPE.RECTANGLE,
        Inches(x), Inches(y), Inches(w), Inches(h),
    )
    shape.fill.solid()
    shape.fill.fore_color.rgb = fill
    if line is None:
        no_line(shape)
    else:
        shape.line.color.rgb = line
        shape.line.width = Pt(width * 72)
    if radius:
        try:
            shape.adjustments[0] = 0.08
        except (IndexError, ValueError):
            pass
    return shape


def ellipse(slide, x, y, w, h, fill, line=None):
    shape = slide.shapes.add_shape(MSO_SHAPE.OVAL, Inches(x), Inches(y), Inches(w), Inches(h))
    shape.fill.solid()
    shape.fill.fore_color.rgb = fill
    if line is None:
        no_line(shape)
    else:
        shape.line.color.rgb = line
    return shape


def line(slide, x1, y1, x2, y2, color=TEAL, width=1.5):
    from pptx.enum.shapes import MSO_CONNECTOR
    shape = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT,
                                       Inches(x1), Inches(y1), Inches(x2), Inches(y2))
    shape.line.color.rgb = color
    shape.line.width = Pt(width)
    return shape


def text(slide, value, x, y, w, h, size=18, color=WHITE, bold=False, italic=False,
         font=FONT, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP, line_spacing=1.05,
         margins=(0.02, 0.02, 0.02, 0.02)):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    frame = box.text_frame
    frame.clear()
    frame.word_wrap = True
    frame.margin_left = Inches(margins[0])
    frame.margin_right = Inches(margins[1])
    frame.margin_top = Inches(margins[2])
    frame.margin_bottom = Inches(margins[3])
    frame.vertical_anchor = anchor
    paragraph = frame.paragraphs[0]
    paragraph.alignment = align
    paragraph.line_spacing = line_spacing
    run = paragraph.add_run()
    run.text = value
    run.font.name = font
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.italic = italic
    run.font.color.rgb = color
    return box


def brand_image_size(size_pt, font_path=BRAND_FONT):
    """Размер слова «Нейросотрудникѣ» в дюймах при заданном кегле."""
    size_px = max(1, round(size_pt / 72 * BRAND_DPI))
    font = ImageFont.truetype(str(font_path), size_px)
    box = font.getbbox(BRAND)
    return (box[2] - box[0]) / BRAND_DPI, (box[3] - box[1]) / BRAND_DPI


def brand_picture(slide, x, y, size_pt, color, font_path=BRAND_FONT, alt=BRAND, name=None):
    """Вставить слово фирменным шрифтом картинкой (PNG 300 dpi, прозрачный фон)."""
    size_px = max(1, round(size_pt / 72 * BRAND_DPI))
    font = ImageFont.truetype(str(font_path), size_px)
    box = font.getbbox(BRAND)
    width_px, height_px = box[2] - box[0], box[3] - box[1]
    image = Image.new("RGBA", (width_px, height_px), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    draw.text((-box[0], -box[1]), BRAND, font=font, fill=tuple(color) + (255,))
    buffer = io.BytesIO()
    image.save(buffer, format="PNG", dpi=(BRAND_DPI, BRAND_DPI))
    buffer.seek(0)
    width, height = width_px / BRAND_DPI, height_px / BRAND_DPI
    picture = slide.shapes.add_picture(buffer, Inches(x), Inches(y),
                                       width=Inches(width), height=Inches(height))
    picture.name = name or "brand"
    picture._element.nvPicPr.cNvPr.set("descr", alt)
    return width, height


def _bullet(paragraph, color=TEAL, indent_in=0.24, level_in=-0.24):
    p_pr = paragraph._p.get_or_add_pPr()
    p_pr.set("marL", str(int(Inches(indent_in))))
    p_pr.set("indent", str(int(Inches(level_in))))
    bu_font = p_pr.makeelement(qn("a:buFont"), {"typeface": "Arial"})
    bu_char = p_pr.makeelement(qn("a:buChar"), {"char": "•"})
    p_pr.append(bu_font)
    p_pr.append(bu_char)


def bullets(slide, items, x, y, w, h, size=17, color=SOFT, gap=0.18, accent=True):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    frame = box.text_frame
    frame.clear()
    frame.word_wrap = True
    frame.margin_left = Inches(0.02)
    frame.margin_right = Inches(0.02)
    frame.margin_top = Inches(0.01)
    frame.margin_bottom = Inches(0.01)
    for index, item in enumerate(items):
        paragraph = frame.paragraphs[0] if index == 0 else frame.add_paragraph()
        paragraph.space_after = Pt(gap * 72)
        paragraph.line_spacing = 1.18
        paragraph.alignment = PP_ALIGN.LEFT
        run = paragraph.add_run()
        run.text = item
        run.font.name = FONT
        run.font.size = Pt(size)
        run.font.color.rgb = color
        _bullet(paragraph, accent)
    return box


def chip(slide, label, x, y, w, h=0.38, fill=PANEL_2, color=WHITE, size=11, border=None):
    rect(slide, x, y, w, h, fill, border, radius=True)
    text(slide, label, x + 0.06, y + 0.02, w - 0.12, h - 0.04, size=size, color=color,
         bold=True, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)


def footer(slide, index, source):
    line(slide, 0.65, 7.05, 12.68, 7.05, RGBColor(0x1A, 0x2D, 0x44), 0.8)
    brand_w, _brand_h = brand_picture(slide, 0.65, 7.115, 9, MUTED,
                                     font_path=BRAND_MICRO_FONT,
                                     name="brand_footer_%02d" % index)
    text(slide, " · этап 6 · 18.12.2026", 0.65 + brand_w + 0.01, 7.10, 3.0, 0.22,
         size=9, color=MUTED)
    text(slide, source, 3.8, 7.10, 7.6, 0.22, size=8, color=MUTED,
         align=PP_ALIGN.RIGHT)
    text(slide, "%02d / 12" % index, 11.65, 7.08, 1.03, 0.24, size=9, color=MUTED,
         bold=True, align=PP_ALIGN.RIGHT)


def header(slide, number, eyebrow, title, source):
    line(slide, 0.65, 0.55, 1.05, 0.55, TEAL, 3)
    text(slide, "%02d / %s" % (number, eyebrow), 1.18, 0.38, 8.0, 0.28,
         size=11, color=TEAL, bold=True)
    text(slide, title, 0.65, 0.78, 12.03, 0.78, size=29, color=WHITE, bold=True,
         font=FONT_TITLE)
    line(slide, 0.65, 1.66, 1.9, 1.66, YELLOW, 2)
    footer(slide, number, source)


def add_notes(slide, note):
    slide.notes_slide.notes_text_frame.text = note


def new_slide(prs):
    return prs.slides.add_slide(prs.slide_layouts[6])


# ---------------------------------------------------------------------------
# Слайды
# ---------------------------------------------------------------------------


def slide_01(prs):
    slide = new_slide(prs)
    set_bg(slide)
    ellipse(slide, 9.1, -2.4, 6.4, 6.4, PANEL)
    ellipse(slide, 11.4, 3.7, 3.7, 3.7, PANEL_2)
    line(slide, 0.82, 1.17, 1.55, 1.17, TEAL, 3)
    text(slide, "ЛОКАЛЬНЫЙ ПОМОЩНИК", 1.70, 1.0, 8.0, 0.3,
         size=11, color=TEAL, bold=True)
    title_w, title_h = brand_image_size(58)
    plaque_x, plaque_y = 0.78, 1.75
    plaque_w, plaque_h = title_w + 0.8, title_h + 0.55
    rect(slide, plaque_x, plaque_y, plaque_w, plaque_h, PAPER, radius=True)
    brand_picture(slide, plaque_x + (plaque_w - title_w) / 2,
                  plaque_y + (plaque_h - title_h) / 2,
                  58, BG, name="brand_title")
    text(slide, "для управляющей организации / ТСЖ", 0.84, 3.1, 10.8, 0.72,
         size=26, color=SOFT)
    line(slide, 0.84, 4.2, 2.6, 4.2, YELLOW, 2)
    text(slide, "Документы жителей, нормы и проекты бумаг — на одном компьютере.",
         0.84, 4.47, 10.1, 0.55, size=18, color=MUTED)
    chips = [("локально", 2.0), ("проверяемо", 2.45), ("черновик", 2.25)]
    x = 0.84
    for label, width in chips:
        chip(slide, label, x, 5.42, width, 0.42, fill=PANEL_2, color=TEAL, size=12)
        x += width + 0.18
    text(slide, "01 / 12", 11.65, 7.08, 1.03, 0.24, size=9, color=MUTED,
         bold=True, align=PP_ALIGN.RIGHT)
    add_notes(slide, NOTES[0])


def slide_02(prs):
    slide = new_slide(prs)
    set_bg(slide)
    header(slide, 2, "ПРОБЛЕМА", "Ошибка в цифре дорога", "docs/methodology.md · docs/architecture.md")
    bullets(slide, [
        "Заявления, акты и квитанции приходят в разных форматах.",
        "Поля, сроки и нормы проверяются вручную.",
        "Нормативные ссылки ищутся в разных источниках.",
        "Ошибка в реквизите или сумме ведёт к переписке и штрафу.",
        "Ручная проверка не оставляет следа, который можно показать.",
    ], 0.65, 2.02, 6.25, 4.25, size=17)
    card_y = [2.08, 3.28, 4.48]
    labels = ["ЗАЯВЛЕНИЕ", "АКТ", "КВИТАНЦИЯ"]
    for y, label in zip(card_y, labels):
        rect(slide, 7.35, y, 2.05, 0.82, PANEL, radius=True)
        text(slide, label, 7.55, y + 0.24, 1.7, 0.32, size=12, color=WHITE, bold=True,
             align=PP_ALIGN.CENTER)
        line(slide, 9.5, y + 0.41, 9.9, y + 0.41, TEAL_DIM, 1.5)
    line(slide, 9.53, 2.9, 9.53, 5.1, YELLOW, 2)
    rect(slide, 9.98, 3.24, 2.35, 1.25, PANEL_2, radius=True, line=YELLOW, width=0.015)
    text(slide, "РУЧНАЯ\nПРОВЕРКА", 10.18, 3.49, 1.95, 0.75, size=15, color=WHITE,
         bold=True, align=PP_ALIGN.CENTER, line_spacing=1.0)
    rect(slide, 10.0, 4.85, 2.3, 0.62, RGBColor(0x3A, 0x1A, 0x24), radius=True)
    text(slide, "РИСК ОШИБКИ", 10.15, 5.02, 2.0, 0.26, size=10, color=RED, bold=True,
         align=PP_ALIGN.CENTER)
    add_notes(slide, NOTES[1])


def slide_03(prs):
    slide = new_slide(prs)
    set_bg(slide)
    header(slide, 3, "ЦЕЛЬ И ГИПОТЕЗА", "Цель — проверяемый результат, а не «умный чат»",
           "docs/methodology.md · docs/requirements-map.md")
    bullets(slide, [
        "Цель: локальный гибридный метод обработки документов ЖКХ.",
        "Правила извлекают поля, коды и сроки; LLM формулирует ответ.",
        "Гипотеза: детерминированная проверка делает результат проверяемым.",
        "Новизна — в связке и проверяемости, а не в новой модели.",
        "Практический результат — 14 экранов и три шаблона документов.",
    ], 0.65, 2.02, 6.05, 4.25, size=16)
    steps = [
        ("ЦЕЛЬ", "локальный гибридный метод", TEAL),
        ("ГИПОТЕЗА", "код проверяет — LLM формулирует", BLUE),
        ("ВКЛАД", "связка и проверяемость", YELLOW),
    ]
    x = 7.15
    for index, (label, value, color) in enumerate(steps):
        rect(slide, x, 2.0 + index * 1.28, 4.9, 0.98, PANEL, radius=True,
             line=color, width=0.012)
        text(slide, label, x + 0.22, 2.16 + index * 1.28, 1.3, 0.25, size=10,
             color=color, bold=True)
        text(slide, value, x + 1.35, 2.12 + index * 1.28, 3.35, 0.5, size=15,
             color=WHITE)
        if index < 2:
            line(slide, x + 2.45, 2.98 + index * 1.28, x + 2.45, 3.2 + index * 1.28,
                 color, 1.5)
    rect(slide, 7.15, 5.95, 4.9, 0.58, PANEL_2, radius=True)
    text(slide, "не новая модель, а связка", 7.3, 6.11, 4.55, 0.28, size=12,
         color=TEAL, bold=True, align=PP_ALIGN.CENTER)
    add_notes(slide, NOTES[2])


def arch_box(slide, label, sub, x, y, w=1.82, color=TEAL):
    rect(slide, x, y, w, 1.03, PANEL, radius=True, line=color, width=0.01)
    text(slide, label, x + 0.1, y + 0.2, w - 0.2, 0.3, size=11, color=WHITE, bold=True,
         align=PP_ALIGN.CENTER)
    text(slide, sub, x + 0.08, y + 0.53, w - 0.16, 0.38, size=8.5, color=MUTED,
         align=PP_ALIGN.CENTER)


def slide_04(prs):
    slide = new_slide(prs)
    set_bg(slide)
    header(slide, 4, "АРХИТЕКТУРА", "Один локальный контур", "docs/architecture.md · docs/decision-log.md")
    boxes = [
        ("Сотрудник", "браузер", TEAL),
        ("Streamlit", "интерфейс", TEAL),
        ("Правила", "поля и коды", TEAL),
        ("Локальная LLM", "Ollama", YELLOW),
        ("Нормативная база", "19 пунктов", BLUE),
        ("DOCX / PDF", "журнал", TEAL),
    ]
    x = 0.65
    for index, (label, sub, color) in enumerate(boxes):
        arch_box(slide, label, sub, x, 2.0, color=color)
        if index < len(boxes) - 1:
            line(slide, x + 1.84, 2.5, x + 2.08, 2.5, TEAL_DIM, 1.4)
        x += 2.08
    rect(slide, 0.65, 3.32, 12.03, 0.64, PANEL_2, radius=True)
    text(slide, "модель предлагает — правило решает", 0.8, 3.48, 7.0, 0.32, size=17,
         color=TEAL, bold=True)
    text(slide, "без облачных API · только 127.0.0.1", 8.25, 3.48, 4.2, 0.3, size=11,
         color=MUTED, align=PP_ALIGN.RIGHT)
    bullets(slide, [
        "Всё работает на 127.0.0.1; модель и OCR — локальные процессы.",
        "Правила извлекают поля, проверяют коды и сроки; LLM формулирует ответ.",
        "У каждого перехода есть проверка или граница доверия.",
        "Tesseract и Ollama идут отдельными локальными процессами.",
        "Векторный кэш — в памяти процесса: честная оговорка Т3.",
    ], 0.65, 4.28, 5.85, 2.5, size=15.5)
    rect(slide, 6.8, 4.3, 5.88, 2.24, PANEL, radius=True)
    text(slide, "ГРАНИЦЫ ДОВЕРИЯ", 7.0, 4.45, 2.8, 0.25, size=10, color=YELLOW, bold=True)
    text(slide, "документ", 7.0, 4.83, 1.5, 0.28, size=11, color=MUTED)
    chip(slide, "в контуре", 8.2, 4.76, 1.45, 0.36, fill=RGBColor(0x12, 0x35, 0x31),
         color=TEAL, size=9)
    text(slide, "облако", 10.15, 4.83, 1.15, 0.28, size=11, color=MUTED)
    chip(slide, "не используется", 11.05, 4.76, 1.38, 0.36, fill=PANEL_2, color=MUTED, size=8)
    text(slide, "Модель не решает, что написано в документе: это делают правила и код, "
              "а человек подтверждает спорное.", 7.0, 5.38, 5.4, 0.95, size=12,
         color=SOFT)
    add_notes(slide, NOTES[3])


def slide_05(prs):
    slide = new_slide(prs)
    set_bg(slide)
    header(slide, 5, "ТРАССИРОВКА", "От поля до итога",
           "app.py · services/document_service.py")
    bullets(slide, [
        "Поле: значение извлечено правилом, а не моделью.",
        "Страница, строка и фрагмент показывают источник.",
        "Правило проверяет формат, контрольный разряд или справочник.",
        "Итог: «проверено», «не проверено», «нужна ручная проверка».",
        "Трассировка открывается рядом с оригиналом.",
    ], 0.65, 2.02, 4.85, 4.3, size=15.2)
    rect(slide, 5.72, 2.0, 6.95, 4.35, PANEL, radius=True)
    text(slide, "БИК · 040000000", 5.98, 2.2, 4.4, 0.4, size=20, color=TEAL, bold=True,
         font=FONT_MONO)
    text(slide, "учебный синтетический документ qr_01.pdf", 5.98, 2.65, 6.0, 0.28,
         size=10, color=MUTED)
    rows = [
        ("ГДЕ", "стр. 1, строка 5"),
        ("ФРАГМЕНТ", "Банк: Демо-Банк, БИК 040000000"),
        ("ПРАВИЛО", "правило: БИК"),
        ("ИТОГ", "формат верный"),
    ]
    y = 3.08
    for label, value in rows:
        text(slide, label, 5.98, y, 1.05, 0.26, size=9, color=YELLOW, bold=True)
        text(slide, value, 7.15, y - 0.03, 5.22, 0.44, size=13,
             color=WHITE if label != "ФРАГМЕНТ" else SOFT,
             font=FONT_MONO if label in ("ГДЕ", "ФРАГМЕНТ") else FONT)
        line(slide, 5.98, y + 0.42, 12.35, y + 0.42, RGBColor(0x1A, 0x2D, 0x44), 0.8)
        y += 0.68
    text(slide, "Рядом с полем открывается то же самое:", 5.98, 5.95, 4.4, 0.3,
         size=10, color=MUTED)
    text(slide, "поле → место → фрагмент → правило → итог", 5.98, 6.25, 5.9, 0.35,
         size=12, color=TEAL, bold=True)
    add_notes(slide, NOTES[4])


def slide_06(prs):
    slide = new_slide(prs)
    set_bg(slide)
    header(slide, 6, "ПРОВЕРКИ", "Коды, QR и нормативные ссылки",
           "codes.py · docs/architecture.md · docs/metrics/report-2026-12-15.md")
    text(slide, "РЕКВИЗИТЫ", 0.65, 2.0, 3.0, 0.25, size=10, color=YELLOW, bold=True)
    code_labels = [
        ("ИНН", "контрольный разряд"), ("СНИЛС", "контрольный разряд"),
        ("ОГРН", "контрольный разряд"), ("КПП", "формат + справочник"),
        ("БИК", "формат + справочник"), ("ОКУД", "справочник"),
    ]
    y = 2.38
    for label, note in code_labels:
        rect(slide, 0.65, y, 5.45, 0.48, PANEL, radius=True)
        text(slide, label, 0.85, y + 0.11, 0.8, 0.24, size=11, color=WHITE, bold=True,
             font=FONT_MONO)
        text(slide, note, 1.72, y + 0.12, 3.9, 0.24, size=10, color=MUTED)
        y += 0.56
    text(slide, "МАШИННЫЙ ТЕКСТ", 6.45, 2.0, 3.0, 0.25, size=10, color=YELLOW, bold=True)
    rect(slide, 6.45, 2.38, 6.2, 1.12, PANEL, radius=True)
    text(slide, "QR", 6.68, 2.56, 0.78, 0.4, size=23, color=TEAL, bold=True,
         font=FONT_MONO)
    text(slide, "поля квитанции из QR", 7.55, 2.62, 4.7, 0.3, size=13, color=WHITE)
    text(slide, "штрихкод → номер", 7.55, 2.98, 2.6, 0.26, size=10, color=MUTED)
    rect(slide, 6.45, 3.68, 6.2, 1.12, PANEL, radius=True)
    text(slide, "!", 6.78, 3.86, 0.4, 0.4, size=23, color=YELLOW, bold=True)
    text(slide, "нормативная ссылка", 7.55, 3.92, 4.7, 0.3, size=13, color=WHITE)
    text(slide, "проверяем: есть пункт или статья", 7.55, 4.28, 4.8, 0.26,
         size=10, color=MUTED)
    rect(slide, 6.45, 4.98, 6.2, 1.12, PANEL, radius=True)
    text(slide, "№", 6.78, 5.16, 0.4, 0.4, size=23, color=BLUE, bold=True)
    text(slide, "новое число", 7.55, 5.22, 4.7, 0.3, size=13, color=WHITE)
    text(slide, "в базе или вне базы — видно отдельно", 7.55, 5.58, 4.8, 0.26,
         size=10, color=MUTED)
    text(slide, "Проверка формата — не юридическая правильность. Спорное смотрит сотрудник.",
         0.65, 6.25, 12.0, 0.35, size=12, color=SOFT)
    add_notes(slide, NOTES[5])


def slide_07(prs):
    slide = new_slide(prs)
    set_bg(slide)
    header(slide, 7, "ДЕМО 1 · КВИТАНЦИЯ", "Поля, арифметика, расхождение",
           "test_selfcheck.py · receipt.py · docs/demo-scenarios.md")
    bullet_items = [
        "Поля: период, площадь, услуги, итог.",
        "По каждой услуге: объём × тариф = сумма.",
        "Три услуги дают итог 2 494,71 ₽ — сходится.",
        "При расхождении появляется отдельная строка с разницей.",
        "Суммы и итог считает код, а не модель.",
    ]
    bullets(slide, bullet_items, 0.65, 2.02, 4.3, 4.25, size=14.5)
    rect(slide, 5.15, 2.0, 7.52, 4.28, PANEL, radius=True)
    text(slide, "СВЕРКА КВИТАНЦИИ", 5.4, 2.18, 3.0, 0.26, size=10, color=YELLOW,
         bold=True)
    text(slide, "Расчётный период: Ноябрь 2026", 5.4, 2.52, 6.7, 0.32, size=13,
         color=SOFT)
    headers = [("УСЛУГА", 5.4), ("ОБЪЁМ", 7.55), ("ТАРИФ", 8.75), ("СУММА", 9.95)]
    for label, x in headers:
        text(slide, label, x, 3.0, 1.4, 0.22, size=8, color=MUTED, bold=True)
    rows = [
        ("Тепло", "0,134504", "5 347,41", "719,25"),
        ("Тепло", "0,315083", "5 347,41", "1 684,88"),
        ("Вода", "2,0", "45,29", "90,58"),
    ]
    y = 3.35
    for name, volume, tariff, amount in rows:
        text(slide, name, 5.4, y, 1.6, 0.3, size=12, color=WHITE)
        text(slide, volume, 7.55, y, 1.0, 0.3, size=11, color=SOFT, font=FONT_MONO)
        text(slide, tariff, 8.75, y, 1.0, 0.3, size=11, color=SOFT, font=FONT_MONO)
        text(slide, amount, 9.95, y, 1.2, 0.3, size=11, color=WHITE, font=FONT_MONO)
        line(slide, 5.4, y + 0.38, 12.22, y + 0.38, RGBColor(0x1A, 0x2D, 0x44), 0.7)
        y += 0.48
    rect(slide, 5.4, 5.0, 6.85, 0.64, RGBColor(0x10, 0x32, 0x30), radius=True)
    text(slide, "Итог сходится: 2 494,71 ₽", 5.6, 5.15, 4.4, 0.3, size=15, color=TEAL,
         bold=True)
    rect(slide, 5.4, 5.75, 6.85, 0.5, RGBColor(0x3A, 0x1A, 0x24), radius=True)
    text(slide, "При несовпадении: «Расхождение: сумма услуг … против итога …»",
         5.55, 5.86, 6.55, 0.28, size=10.5, color=RED)
    text(slide, "Квитанция из синтетического корпуса; числа — учебный пример.",
         5.4, 6.35, 6.8, 0.25, size=8.5, color=MUTED)
    add_notes(slide, NOTES[6])


def slide_08(prs):
    slide = new_slide(prs)
    set_bg(slide)
    header(slide, 8, "ДЕМО 2–3 · ЗАКОН И ОТКАЗ", "Ответ по закону и честный отказ",
           "docs/demo-scenarios.md · docs/evidence/t1-2026-12-18.txt")
    rect(slide, 0.65, 2.0, 6.0, 4.25, PANEL, radius=True)
    text(slide, "ЗАКОНЫ · ОТВЕТ ПО БАЗЕ", 0.88, 2.18, 3.4, 0.26, size=10,
         color=TEAL, bold=True)
    text(slide, "«Какая минимальная температура воздуха должна быть в квартире?»",
         0.88, 2.53, 5.5, 0.62, size=12, color=MUTED)
    text(slide, "«В жилых помещениях — не ниже +18 °C; в угловых комнатах — +20 °C.»",
         0.88, 3.2, 5.45, 0.8, size=14, color=WHITE, bold=True)
    text(slide, "Источник: ПП РФ № 354, приложение 1, п. 15", 0.88, 4.05, 5.4, 0.3,
         size=10, color=SOFT, font=FONT_MONO)
    chip(slide, "ссылка на пункт — да", 0.88, 4.55, 2.35, 0.38,
         fill=RGBColor(0x10, 0x32, 0x30), color=TEAL, size=9)
    chip(slide, "чисел вне базы — 0", 3.38, 4.55, 2.3, 0.38,
         fill=RGBColor(0x10, 0x32, 0x30), color=TEAL, size=9)
    text(slide, "заголовок и ключевые слова — только формулировки", 0.88, 5.15,
         5.5, 0.3, size=9.5, color=MUTED)
    text(slide, "Ответ — черновик; сотрудник сверяет первоисточник.", 0.88, 5.6,
         5.4, 0.3, size=10, color=SOFT)
    rect(slide, 6.96, 2.0, 5.72, 4.25, PANEL, radius=True)
    text(slide, "ДОКУМЕНТ · ОТКАЗ", 7.2, 2.18, 3.4, 0.26, size=10, color=YELLOW,
         bold=True)
    text(slide, "damaged_01.pdf", 7.2, 2.5, 3.4, 0.3, size=13, color=SOFT,
         font=FONT_MONO)
    text(slide, "В PDF нет страниц.", 7.2, 2.98, 4.7, 0.45, size=22, color=WHITE,
         bold=True)
    text(slide, "Загрузите документ со страницами.", 7.2, 3.5, 4.8, 0.32, size=13,
         color=TEAL)
    chip(slide, "код ошибки: empty_pdf", 7.2, 4.05, 2.55, 0.4, fill=PANEL_2,
         color=YELLOW, size=9.5)
    line(slide, 7.2, 4.72, 12.2, 4.72, RGBColor(0x1A, 0x2D, 0x44), 0.8)
    text(slide, "В журнал: код, тип, размер, время — без текста и имени файла.",
         7.2, 4.95, 5.15, 0.65, size=11, color=SOFT)
    add_notes(slide, NOTES[7])


def slide_09(prs):
    slide = new_slide(prs)
    set_bg(slide)
    header(slide, 9, "КОНСТРУКТОР ДОКУМЕНТОВ", "Из разбора — в проект документа",
           "services/docgen.py · docs/architecture.md · docs/limitations.md")
    steps = [
        ("01", "Разбор", "поля и коды"),
        ("02", "Шаблон", "3 формы"),
        ("03", "DOCX / PDF", "выгрузка"),
        ("04", "Журнал", "метаданные"),
    ]
    x = 0.65
    for index, (number, label, sub) in enumerate(steps):
        rect(slide, x, 2.0, 2.18, 1.02, PANEL, radius=True, line=TEAL_DIM, width=0.01)
        text(slide, number, x + 0.18, 2.16, 0.45, 0.3, size=11, color=YELLOW, bold=True)
        text(slide, label, x + 0.64, 2.12, 1.4, 0.32, size=12, color=WHITE, bold=True)
        text(slide, sub, x + 0.18, 2.56, 1.8, 0.26, size=9, color=MUTED)
        if index < 3:
            line(slide, x + 2.2, 2.5, x + 2.48, 2.5, TEAL_DIM, 1.2)
        x += 2.45
    bullets(slide, [
        "Три шаблона: акт осмотра, предписание, ответ на обращение.",
        "Поля берутся из последнего разбора и расчёта.",
        "Незаполненное поле помечено «[не заполнено]».",
        "В журнал — только метаданные, без значений полей.",
        "Подпись и отправку делает человек.",
    ], 0.65, 3.47, 6.7, 2.9, size=15.2)
    rect(slide, 7.55, 3.35, 5.13, 2.65, PANEL_2, radius=True, line=YELLOW, width=0.018)
    text(slide, "ЧЕРНОВИК", 7.85, 3.62, 2.3, 0.36, size=20, color=YELLOW, bold=True)
    text(slide, "Требует проверки сотрудником", 7.85, 4.06, 4.4, 0.38, size=16,
         color=WHITE, bold=True)
    line(slide, 7.85, 4.62, 11.9, 4.62, YELLOW, 1)
    text(slide, "Шаблоны — рабочие формы проекта, а не официальные бланки.",
         7.85, 4.85, 4.55, 0.65, size=12, color=SOFT)
    text(slide, "подписывает человек", 7.85, 5.55, 3.4, 0.28, size=10, color=TEAL,
         bold=True)
    add_notes(slide, NOTES[8])


def slide_10(prs):
    slide = new_slide(prs)
    set_bg(slide)
    header(slide, 10, "МЕТРИКИ", "Что измерено",
           "docs/stage7-report.md · docs/metrics/experiments.md")
    text(slide, "F1 ИЗВЛЕЧЕНИЯ ПОЛЕЙ", 0.65, 2.0, 3.4, 0.25, size=10, color=YELLOW,
         bold=True)
    cards = [
        ("ТЕКСТ", "0,995", TEAL, "сильная сторона"),
        ("СКАН", "0,933", BLUE, "после OCR 20.12"),
        ("ФОТО", "0,838", YELLOW, "выросло с 0,526"),
    ]
    x = 0.65
    for label, value, color, note in cards:
        rect(slide, x, 2.37, 3.35, 1.55, PANEL, radius=True, line=color, width=0.014)
        text(slide, label, x + 0.22, 2.55, 2.0, 0.24, size=10, color=color, bold=True)
        text(slide, value, x + 0.2, 2.82, 2.85, 0.62, size=32, color=WHITE, bold=True,
             font=FONT_MONO)
        text(slide, note, x + 0.22, 3.48, 2.9, 0.25, size=9.5, color=MUTED)
        x += 3.58
    metrics = [
        ("КОДЫ ВЕРНЫ", "26 из 30", "ложных 1 · пропущено 4"),
        ("ОТКАЗЫ", "4 из 4", "корректно отклонены"),
        ("МЕДИАНА", "5,38 с", "p95 — 12,50 с"),
    ]
    position = [
        (0.65, 4.2), (4.76, 4.2), (8.87, 4.2),
    ]
    for (label, value, note), (x, y) in zip(metrics, position):
        rect(slide, x, y, 2.46, 1.25, PANEL_2, radius=True)
        text(slide, label, x + 0.18, y + 0.16, 2.1, 0.22, size=8, color=YELLOW, bold=True)
        text(slide, value, x + 0.18, y + 0.47, 2.1, 0.42, size=22, color=TEAL,
             bold=True, font=FONT_MONO)
        text(slide, note, x + 0.18, y + 0.92, 2.1, 0.22, size=8.5, color=MUTED)
    text(slide, "30 документов из 34 измерены; 4 отклонены", 0.65, 5.75, 6.5, 0.32,
         size=13, color=WHITE, bold=True)
    text(slide, "30 синтетических документов · один последовательный прогон · без Ollama · OCR 20.12.2026",
         0.65, 6.12, 8.8, 0.28, size=9, color=MUTED)
    rect(slide, 9.45, 5.62, 3.25, 0.82, RGBColor(0x2A, 0x24, 0x12), radius=True)
    text(slide, "это конвейер, а не реальные квитанции", 9.65, 5.83, 2.85, 0.42,
         size=10.5, color=YELLOW, bold=True)
    add_notes(slide, NOTES[9])


def slide_11(prs):
    slide = new_slide(prs)
    set_bg(slide)
    header(slide, 11, "ОГРАНИЧЕНИЯ", "Честные границы", "docs/limitations.md")
    rows = [
        ("01", "Рукописный текст и слабые фото", "не читаются надёжно"),
        ("02", "База — 19 пунктов из 8 открытых актов", "не всё законодательство"),
        ("03", "Шаблоны — рабочие формы", "не официальные бланки"),
        ("04", "Ручные метрики ссылок и утверждений", "ссылка 8/9, поддержка 7/9"),
        ("05", "Холодный / тёплый запуск и пилот", "6,96 / 4,95 с; пилот — нет"),
    ]
    y = 2.0
    for number, label, note in rows:
        rect(slide, 0.65, y, 8.0, 0.68, PANEL, radius=True)
        text(slide, number, 0.86, y + 0.19, 0.45, 0.26, size=10, color=YELLOW, bold=True)
        text(slide, label, 1.38, y + 0.17, 4.55, 0.3, size=13, color=WHITE)
        text(slide, note, 5.85, y + 0.18, 2.55, 0.28, size=10, color=MUTED,
             align=PP_ALIGN.RIGHT)
        y += 0.8
    rect(slide, 9.0, 2.0, 3.7, 2.65, PANEL_2, radius=True, line=YELLOW, width=0.014)
    text(slide, "ЭКОНОМИЧЕСКИЙ ЭФФЕКТ", 9.25, 2.22, 2.9, 0.25, size=9, color=YELLOW,
         bold=True)
    text(slide, "не заявлен", 9.25, 2.62, 2.9, 0.5, size=25, color=WHITE, bold=True)
    text(slide, "нужен пилот и замер времени сотрудника", 9.25, 3.28, 2.85, 0.65,
         size=11, color=SOFT)
    text(slide, "Это не оправдание, а граница вывода.", 9.25, 4.08, 2.85, 0.35,
         size=10, color=TEAL, bold=True)
    text(slide, "Пилот этапа 7 — следующий шаг, а не выданный результат.", 0.65, 6.2,
         12.0, 0.35, size=12, color=SOFT)
    add_notes(slide, NOTES[10])


def slide_12(prs):
    slide = new_slide(prs)
    set_bg(slide)
    header(slide, 12, "ВКЛАД И ДАЛЬШЕ", "Вклад и что дальше",
           "docs/methodology.md · docs/requirements-map.md")
    text(slide, "ВКЛАД", 0.65, 2.0, 2.0, 0.25, size=10, color=YELLOW, bold=True)
    text(slide, "Разработан и оценён гибридный метод локальной обработки документов ЖКХ "
              "с детерминированной верификацией извлечённых данных и нормативных ссылок.",
         0.65, 2.37, 9.1, 1.1, size=22, color=WHITE, bold=True, line_spacing=1.15)
    line(slide, 0.65, 3.68, 3.3, 3.68, TEAL, 2)
    bullets(slide, [
        "Сильная сторона: текст, отказы, коды, локальный контур.",
        "Слабые места: фото, полнота базы, ручная рубрика.",
        "Следующий шаг: площадка, пилот, замер времени и ошибок.",
        "Цель пилота — проверить эффект, а не «доказать» его заранее.",
    ], 0.65, 3.95, 6.3, 2.2, size=14.5)
    steps = [("ПИЛОТ", "площадка"), ("ЗАМЕР", "время и ошибки"), ("РЕШЕНИЕ", "эффект")]
    x = 7.35
    for index, (label, note) in enumerate(steps):
        rect(slide, x, 3.95, 1.72, 0.86, PANEL, radius=True, line=TEAL_DIM, width=0.01)
        text(slide, label, x + 0.12, 4.12, 1.48, 0.26, size=10, color=TEAL, bold=True,
             align=PP_ALIGN.CENTER)
        text(slide, note, x + 0.1, 4.41, 1.52, 0.22, size=8.5, color=MUTED,
             align=PP_ALIGN.CENTER)
        if index < 2:
            line(slide, x + 1.74, 4.38, x + 1.9, 4.38, TEAL_DIM, 1.1)
        x += 1.92
    rect(slide, 7.35, 5.25, 5.24, 1.0, PANEL_2, radius=True)
    text(slide, "github.com/W402E/neuro-employee", 7.55, 5.43, 4.85, 0.3, size=12,
         color=TEAL, bold=True)
    text(slide, "ветка main · README · docs/requirements-map.md", 7.55, 5.78, 4.8, 0.25,
         size=9, color=MUTED)
    text(slide, "Спасибо. Готов ответить на вопросы.", 0.65, 6.42, 6.5, 0.32, size=13,
         color=SOFT)
    add_notes(slide, NOTES[11])


# ---------------------------------------------------------------------------
# Сборка и проверка
# ---------------------------------------------------------------------------


def build():
    for font in (BRAND_FONT, BRAND_MICRO_FONT):
        if not font.exists():
            raise SystemExit("Не найден фирменный шрифт с «ѣ»: %s" % font)
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    for draw in (slide_01, slide_02, slide_03, slide_04, slide_05, slide_06,
                 slide_07, slide_08, slide_09, slide_10, slide_11, slide_12):
        draw(prs)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    prs.save(OUT)

    # Обязательная проверка после сохранения: число слайдов и заметки на месте.
    check = Presentation(OUT)
    if len(check.slides) != 12:
        raise SystemExit("В колоде не 12 слайдов")
    for index, slide in enumerate(check.slides, 1):
        note = slide.notes_slide.notes_text_frame.text.strip()
        if not note:
            raise SystemExit("Нет заметок на слайде %d" % index)
        if not any(shape.name.startswith("brand_") for shape in slide.shapes):
            raise SystemExit("Нет фирменной картинки на слайде %d" % index)
        if slide.shapes.title:  # на пустом макете заголовков нет; это не ошибка
            continue
    print("Сохранено:", OUT)
    print("Слайдов:", len(check.slides))
    print("Заметки:", sum(1 for s in check.slides if s.notes_slide.notes_text_frame.text.strip()))


if __name__ == "__main__":
    build()
