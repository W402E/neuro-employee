"""Большая схема работы приложения «Нейросотрудникѣ» — лист A1 (841 × 594 мм).

`poster_svg()` собирает один SVG; `build_files(folder)` сохраняет SVG и PDF
через pymupdf. Цифры в кружках — модули из легенды (раздел 5).
"""

from __future__ import annotations

import html
from pathlib import Path

import pymupdf
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parent
BRAND_FONT = ROOT.parent / "Нейросотрудник-Ять.ttf"
BRAND_WORD = "Нейросотрудникѣ"

W, H = 2384, 1684

_INK = "#16202b"
_MUTED = "#44566c"
_BORDER = "#cfd8e3"
_LINE = "#5b6e84"
_BG = "#f4f7fb"

_BLUE = "#1f5f9e"
_GREEN = "#2a7f62"
_AMBER = "#b26b00"
_VIOLET = "#6a4c93"


def _e(text) -> str:
    return html.escape(str(text))


def _brand_word_path(x, y, size):
    """Кривая SVG для слова «Нейросотрудникѣ» фирменным шрифтом."""
    font = TTFont(BRAND_FONT)
    glyphs = font.getGlyphSet()
    cmap = font.getBestCmap()
    scale = size / font["head"].unitsPerEm
    pen = SVGPathPen(glyphs)
    cursor = 0.0
    for char in BRAND_WORD:
        name = cmap[ord(char)]
        glyphs[name].draw(TransformPen(pen, (scale, 0, 0, -scale, x + cursor, y)))
        cursor += font["hmtx"].metrics[name][0] * scale
    return pen.getCommands(), cursor


def _text(x, y, s, size=14, weight=None, color=_INK, anchor=None):
    w_attr = f' font-weight="{weight}"' if weight else ""
    a_attr = f' text-anchor="{anchor}"' if anchor else ""
    return (f'<text x="{x}" y="{y}" font-size="{size}"{w_attr}{a_attr} '
            f'fill="{color}">{_e(s)}</text>')


def _badge(cx, cy, num, color=_BLUE) -> str:
    return (
        f'<circle cx="{cx}" cy="{cy}" r="11" fill="{color}"/>'
        f'<text x="{cx}" y="{cy + 4.5}" font-size="13" font-weight="700" '
        f'text-anchor="middle" fill="#ffffff">{_e(num)}</text>'
    )


def _box(x, y, w, h, title, lines=(), accent=_BLUE, tsize=15.5, lsize=12.5,
         gap=16, badges=()) -> str:
    parts = [
        f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="#ffffff" '
        f'stroke="{_BORDER}" stroke-width="1.8"/>',
        f'<rect x="{x + 5}" y="{y + 6}" width="5" height="{h - 12}" rx="2.5" '
        f'fill="{accent}"/>',
        f'<text x="{x + 18}" y="{y + 22}" font-size="{tsize}" font-weight="700" '
        f'fill="{_INK}">{_e(title)}</text>',
    ]
    for i, line in enumerate(lines):
        ty = y + 22 + (tsize + 3) + i * gap
        parts.append(f'<text x="{x + 18}" y="{ty}" font-size="{lsize}" '
                     f'fill="{_MUTED}">{_e(line)}</text>')
    for i, num in enumerate(badges):
        parts.append(_badge(x + w - 16 - 26 * i, y + 16, num))
    return "".join(parts)


def _diamond(cx, cy, w, h, lines, accent=_AMBER, size=12.5) -> str:
    x1, x2 = cx - w // 2, cx + w // 2
    y1, y2 = cy - h // 2, cy + h // 2
    out = [f'<polygon points="{cx},{y1} {x2},{cy} {cx},{y2} {x1},{cy}" '
           f'fill="#fff8ea" stroke="{accent}" stroke-width="1.8"/>']
    n = len(lines)
    start = cy - (n - 1) * 7 + 4
    for i, line in enumerate(lines):
        out.append(f'<text x="{cx}" y="{start + i * 14}" font-size="{size}" '
                   f'font-weight="600" text-anchor="middle" fill="{_INK}">'
                   f'{_e(line)}</text>')
    return "".join(out)


def _line(d, color=_LINE, width=1.8) -> str:
    return (f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{width}"/>')


def _arrow(d, color=_LINE, width=1.8) -> str:
    return (f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{width}" '
            f'marker-end="url(#ps-arrow)"/>')


def _label(x, y, s, color=_LINE, size=11.5) -> str:
    return (f'<text x="{x}" y="{y}" font-size="{size}" font-style="italic" '
            f'fill="{color}">{_e(s)}</text>')


def _panel(x, y, w, h, num, title, subtitle="") -> str:
    out = [f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="14" '
           f'fill="#ffffff" stroke="{_BORDER}" stroke-width="1.8"/>',
           _text(x + 16, y + 30, f"{num}. {title}", size=21, weight="700")]
    if subtitle:
        out.append(_text(x + 16, y + 52, subtitle, size=13, color=_MUTED))
    return "".join(out)


# ------------------------------------------------------------------ панель 1
def _panel1() -> str:
    x, y, w, h = 30, 126, 1120, 620
    out = [_panel(x, y, w, h, 1,
                  "Streamlit-интерфейс: дерево страниц, роли и зависимости",
                  "14 страниц · вход с титульного листа · каждая страница открывается по адресу ?page=<ключ>")]
    out.append(_box(430, 194, 320, 46, "1 · Титульный лист",
                    ["заставка «ВеДОМости» · вход"], tsize=15, lsize=11.5))
    out.append(_line("M590,240 V252 H296 M590,252 H854"))
    out.append(_arrow("M296,252 V266"))
    out.append(_arrow("M854,252 V266"))
    out.append(_box(46, 266, 500, 84, "Работа с документами",
                    ["2 · Документ — фото/файл → поля, коды, карточка",
                     "5 · Бланки приложений — лист A4, PDF/HTML"],
                    tsize=15, lsize=12))
    out.append(_box(584, 266, 540, 84, "3 · Законы · 4 · Закон целиком",
                    ["8 документов: карточки, поиск, читалка, реквизиты",
                     "ответ по норме — ссылка на пункт"],
                    tsize=15, lsize=12))
    out.append(_box(46, 370, 500, 84, "6 · Собственник",
                    ["7 · Расчёт за месяц · 8 · Сверка квитанции",
                     "9 · Заявление — конструктор документов"],
                    tsize=15, lsize=12))
    out.append(_box(584, 370, 540, 84, "10 · Управляющая компания",
                    ["начисления (7) · квитанции и бланки (5)",
                     "обращения жителей (2) · план развития"],
                    tsize=15, lsize=12))
    out.append(_box(46, 474, 500, 84, "11–13 · Справочники",
                    ["11 · Тарифы и нормативы · 12 · Сокращения",
                     "13 · О приложении"],
                    tsize=15, lsize=12))
    out.append(_box(584, 474, 540, 84, "14 · Карта сайта",
                    ["все 14 страниц + эта схема"],
                    tsize=15, lsize=12))
    out.append(_arrow("M296,350 V370"))
    out.append(_arrow("M854,350 V370"))
    out.append(_arrow("M296,454 V474"))
    out.append(_arrow("M854,454 V474"))
    out.append(_text(46, 590,
                     "Роли: • общее · С собственник (6–9) · УК управляющая компания (10)", size=13, color=_MUTED))
    out.append(_text(46, 612,
                     "Ключи: home · doc · laws · law · blanks · owner · calc · check · claim · uk · tariffs · glossary · about · map",
                     size=12, color=_MUTED))
    out.append(_text(46, 640, "Зависимости между страницами (что откуда берёт данные):",
                     size=14.5, weight="700"))
    deps_left = [
        "• 3 Законы → 5 Бланки — листы из приложений закона",
        "• 3 Законы → ответ по норме: ссылка на пункт",
        "• 11 Тарифы → 7 Расчёт — только официальные тарифы",
        "• 7 Расчёт + 2 Документ → 8 Сверка квитанции",
        "• 8 Сверка → 9 Заявление — расхождение = повод",
    ]
    deps_right = [
        "• 2 Документ → 9 Заявление — последний разбор",
        "• 12 Сокращения → 2 Документ — расшифровки",
        "• 10 УК → 7 Расчёт · 5 Бланки · 2 Обращения",
        "• 14 Карта сайта → все 14 страниц и схема",
    ]
    for i, line in enumerate(deps_left):
        out.append(_text(46, 664 + i * 19, line, size=12.5, color=_MUTED))
    for i, line in enumerate(deps_right):
        out.append(_text(590, 664 + i * 19, line, size=12.5, color=_MUTED))
    return "".join(out)


# ------------------------------------------------------------------ панель 2
def _panel2() -> str:
    x, y, w, h = 30, 766, 1120, 620
    out = [_panel(x, y, w, h, 2, "Поток «Документ»: от файла до карточки",
                  "Ромбы — решения и ветвления; цветной ромб — проверка, результат которой виден в трассировке.")]
    out.append(_box(46, 834, 180, 58, "Файл", ["PDF · скан · фото"], badges=(3,), tsize=14.5))
    out.append(_arrow("M226,863 H270"))
    out.append(_diamond(360, 863, 180, 78, ["Текст PDF есть?"], size=11.5))
    out.append(_arrow("M450,863 H480"))
    out.append(_label(455, 853, "да"))
    out.append(_box(480, 834, 190, 58, "Текст из PDF", ["PyMuPDF: страницы"], badges=(3,), tsize=14.5))
    out.append(_arrow("M360,902 V938"))
    out.append(_label(366, 924, "нет"))
    out.append(_diamond(360, 976, 180, 78, ["Tesseract есть?"], size=11.5))
    out.append(_arrow("M450,976 H480"))
    out.append(_label(455, 966, "да"))
    out.append(_box(480, 947, 190, 58, "OCR", ["Tesseract · 4 поворота"], badges=(4,), tsize=14.5))
    out.append(_arrow("M360,1015 V1042"))
    out.append(_label(366, 1034, "нет"))
    out.append(_box(480, 1020, 250, 52, "Деградация", ["только текст PDF + сообщение"],
                    accent=_AMBER, tsize=13.5, lsize=11))
    out.append(_box(700, 870, 240, 78, "Правила (код)",
                    ["doc_fields · document_service", "трассировка: поле → страница →",
                     "строка → фрагмент → правило → итог"],
                    badges=(5, 6), tsize=14.5, lsize=11, gap=15))
    out.append(_arrow("M670,863 H690 V909 H700"))
    out.append(_line("M670,976 H690 V909"))
    out.append(_arrow("M940,909 H980"))
    out.append(_diamond(1060, 909, 160, 78, ["Коды верны?"], size=11.5))
    out.append(_arrow("M1060,948 V1000"))
    out.append(_box(890, 1000, 250, 46, "да — «проверено»", ["нет — причина: разряд / формат"],
                    accent=_GREEN, tsize=12.5, lsize=10.5))
    out.append(_line("M820,948 V1060 H200 M820,1060 H930"))
    for cx in (200, 560, 930):
        out.append(_arrow(f"M{cx},1060 V1092"))
    out.append(_diamond(200, 1130, 200, 76, ["QR / штрихкод", "найден?"], size=11.5))
    out.append(_diamond(560, 1130, 200, 76, ["Таблица по", "линиям?"], size=11.5))
    out.append(_diamond(930, 1130, 200, 76, ["Тип документа", "определён?"], size=11.5))
    out.append(_arrow("M200,1168 V1176"))
    out.append(_box(70, 1176, 260, 44, "да: zxing — реквизиты", ["нет: пропуск"],
                    accent=_GREEN, tsize=12.5, lsize=10.5))
    out.append(_arrow("M560,1168 V1176"))
    out.append(_box(440, 1176, 240, 44, "да: сетка → клетки → CSV", ["нет: пропуск"],
                    accent=_GREEN, tsize=12.5, lsize=10.5))
    out.append(_arrow("M930,1168 V1176"))
    out.append(_box(810, 1176, 240, 44, "акт · заявление", ["квитанция · иное"],
                    accent=_BLUE, tsize=12.5, lsize=10.5))
    out.append(_arrow("M560,1220 V1270"))
    out.append(_box(46, 1270, 1080, 76, "Карточка документа на экране «Документ»",
                    ["поля + трассировка + проверенные коды + QR/штрихкод + таблица",
                     "кнопка «Собрать документ из этого разбора» → Конструктор (9 Заявление)"],
                    tsize=16, lsize=13, gap=18))
    return "".join(out)


# ------------------------------------------------------------------ панель 3
def _panel3() -> str:
    x, y, w, h = 1190, 126, 1164, 480
    out = [_panel(x, y, w, h, 3, "Поток «Законы»: ответ с проверяемой ссылкой",
                  "Модель получает только найденные пункты; ссылку и числа проверяет код. Ромбы — точки отказа.")]
    out.append(_box(1370, 186, 260, 42, "Вопрос пользователя", tsize=14.5))
    out.append(_arrow("M1500,228 V246"))
    out.append(_box(1310, 246, 380, 46, "Поиск по базе",
                    ["19 пунктов из 8 актов · bge-m3"], badges=(9, 10), tsize=14, lsize=11.5))
    out.append(_arrow("M1500,292 V308"))
    out.append(_diamond(1500, 340, 240, 64, ["Пункты найдены?"], size=12.5))
    out.append(_arrow("M1620,340 H1710"))
    out.append(_label(1628, 330, "нет"))
    out.append(_box(1710, 316, 630, 48, "Честный отказ", ["«в базе нет ответа» — без выдумок"],
                    accent=_AMBER, tsize=13.5, lsize=11.5))
    out.append(_arrow("M1500,372 V394"))
    out.append(_label(1508, 388, "да"))
    out.append(_diamond(1500, 426, 240, 64, ["Ollama доступна?"], size=12.5))
    out.append(_arrow("M1620,426 H1710"))
    out.append(_label(1628, 416, "нет"))
    out.append(_box(1710, 402, 630, 48, "Без модели", ["найденные пункты показать без формулировки"],
                    accent=_GREEN, tsize=13.5, lsize=11.5))
    out.append(_arrow("M1500,458 V476"))
    out.append(_label(1508, 472, "да"))
    out.append(_box(1290, 476, 420, 44, "Локальная LLM · qwen2.5:3b",
                    ["3 вызова: ответ → заголовок → ключевые слова"],
                    accent=_VIOLET, badges=(11,), tsize=13.5, lsize=11))
    out.append(_arrow("M1500,520 V536"))
    out.append(_diamond(1500, 570, 300, 66, ["Ссылка на пункт есть?", "чисел вне базы — 0?"], size=11.5))
    out.append(_arrow("M1650,570 H1710"))
    out.append(_label(1656, 560, "нет"))
    out.append(_box(1710, 546, 630, 48, "Предупреждение",
                    ["ссылка не подтверждена / число вне базы — на экран"],
                    accent=_AMBER, tsize=13.5, lsize=11.5))
    out.append(_text(1210, 600, "да → ответ с проверяемой ссылкой на экран",
                     size=12, color=_GREEN))
    return "".join(out)


# ------------------------------------------------------------------ панель 4
def _panel4() -> str:
    x, y, w, h = 1190, 620, 1164, 420
    out = [_panel(x, y, w, h, 4, "Расчёт, сверка квитанции и конструктор документов",
                  "Ромбы — условия; результат конструктора — всегда черновик, подпись за сотрудником.")]
    out.append(_box(1206, 678, 190, 58, "11 · Тарифы", ["официальные источники"],
                    badges=(14,), tsize=14, lsize=11.5))
    out.append(_arrow("M1396,707 H1420"))
    out.append(_box(1420, 678, 220, 58, "7 · Расчёт за месяц",
                    ["ПП 354 · объём × тариф", "доп. услуги — отдельно"],
                    badges=(12,), tsize=14, lsize=11, gap=14))
    out.append(_arrow("M1640,707 H1660"))
    out.append(_box(1660, 678, 220, 58, "8 · Сверка квитанции",
                    ["поля квитанции против расчёта"], badges=(12,), tsize=14, lsize=11))
    out.append(_arrow("M1880,707 H1935"))
    out.append(_diamond(2020, 707, 170, 62, ["Расхождение > 2 коп?"], size=11.5))
    out.append(_arrow("M2020,738 V752"))
    out.append(_box(1900, 752, 380, 44, "да — повод для заявления", ["нет — сходится"],
                    accent=_GREEN, tsize=12.5, lsize=11))
    out.append(_line("M1770,736 V818 H1356"))
    out.append(_arrow("M1356,818 V832"))
    out.append(_box(1206, 832, 300, 58, "9 · Заявление — конструктор",
                    ["3 шаблона: акт осмотра, предписание, ответ"],
                    accent=_VIOLET, badges=(13,), tsize=14, lsize=11))
    out.append(_arrow("M1506,861 H1550"))
    out.append(_diamond(1630, 861, 160, 56, ["Все поля заполнены?"], size=11))
    out.append(_arrow("M1630,889 V908"))
    out.append(_box(1500, 908, 250, 44, "нет → подсветка", ["«[не заполнено]» видно сотруднику"],
                    accent=_AMBER, tsize=12.5, lsize=10.5))
    out.append(_arrow("M1710,861 H1760"))
    out.append(_label(1716, 852, "да"))
    out.append(_box(1760, 830, 200, 54, "Сборка документа", ["DOCX/PDF · номер и дата"],
                    tsize=13.5, lsize=11))
    out.append(_arrow("M1960,857 H1990"))
    out.append(_box(1990, 830, 170, 54, "Журнал", ["номер · шаблон · дата"],
                    tsize=13.5, lsize=11))
    out.append(_arrow("M2075,884 V930"))
    out.append(_box(1760, 930, 570, 46, "Штамп на каждом результате",
                    ["«Черновик. Требует проверки сотрудником.» → подписывает человек"],
                    accent=_AMBER, tsize=13, lsize=11))
    return "".join(out)


# ------------------------------------------------------------------ панель 5
_ROWS1 = [
    "1  Титульный лист — вход, заставка, разделы, карта",
    "2  Документ — поля, трассировка, коды, QR, таблица CSV",
    "3  Законы — 8 документов: карточки, поиск, читалка",
    "4  Закон целиком — читалка: оглавление, текст, реквизиты",
    "5  Бланки приложений — лист A4 из приложения, PDF/HTML",
    "6  Собственник — обзор: расчёт, сверка, заявление",
    "7  Расчёт за месяц — ПП 354, тарифы, доп. услуги",
]
_ROWS2 = [
    "8  Сверка квитанции — поля, арифметика, расхождения",
    "9  Заявление — конструктор: 3 шаблона, DOCX/PDF, журнал",
    "10  Управляющая компания — начисления, квитанции, обращения",
    "11  Тарифы и нормативы — только официальные источники",
    "12  Сокращения — библиотека расшифровок (54 записи)",
    "13  О приложении — устройство, объёмы, честные границы",
    "14  Карта сайта — все 14 страниц + эта схема",
]
_LEGEND1 = [
    "1 — app.py · интерфейс Streamlit, 14 страниц",
    "2 — sitemap.py · дерево страниц и карта сайта",
    "3 — document_io.py · чтение файла, сигнатура, лимиты",
    "4 — recognition.py · Tesseract, 4 поворота",
    "5 — document_service.py · поля, трассировка",
    "6 — doc_fields.py · поля документа по правилам",
    "7 — codes.py · ИНН·СНИЛС·ОГРН·КПП·БИК·ОКУД, QR",
    "8 — table_grid.py · сетка по линиям, клетки, CSV",
    "9 — core.py · поиск (bge-m3), ответ модели, цитата",
]
_LEGEND2 = [
    "10 — data/laws/, knowledge_base.json · 19 пунктов, 8 актов",
    "11 — Ollama qwen2.5:3b · локальная модель, 3 вызова",
    "12 — receipt.py · сверка квитанции, ПП 354",
    "13 — docgen.py, act_service.py · конструктор, журнал",
    "14 — laws.py, reader.py, blanks.py · каталог, читалка, бланки",
    "15 — glossary.py · 54 сокращения, советы по съёмке",
    "16 — tools/check_all.py, tests/ · 90 проверок",
    "17 — .streamlit/config.toml · локальный контур, без телеметрии",
    "18 — scheme.py / scheme_poster.py · эта схема и лист A1",
]


def _panel5() -> str:
    x, y, w, h = 1190, 1054, 1164, 532
    out = [_panel(x, y, w, h, 5, "Возможности по страницам и легенда модулей",
                  "Цифры в кружках на схеме — модули и файлы из легенды ниже.")]
    for i, line in enumerate(_ROWS1):
        out.append(_text(1206, 1110 + i * 24, line, size=13))
    for i, line in enumerate(_ROWS2):
        out.append(_text(1770, 1110 + i * 24, line, size=13))
    out.append(_text(1206, 1296, "Легенда модулей (цифры в кружках на схеме):",
                     size=15, weight="700"))
    for i, line in enumerate(_LEGEND1):
        out.append(_text(1206, 1318 + i * 22, line, size=12))
    for i, line in enumerate(_LEGEND2):
        out.append(_text(1770, 1318 + i * 22, line, size=12))
    return "".join(out)


def poster_svg() -> str:
    """Собрать SVG большого листа A1."""
    prefix = "Схема работы приложения «"
    prefix_width = pymupdf.Font("tibo").text_length(prefix, 40)
    brand_path, brand_width = _brand_word_path(30 + prefix_width, 56, 40)
    body = [
        f'<rect x="0" y="0" width="{W}" height="{H}" fill="{_BG}"/>',
        _text(30, 56, prefix, size=40, weight="700"),
        f'<path id="brand-word" d="{brand_path}" fill="{_INK}"/>',
        _text(30 + prefix_width + brand_width, 56, "»", size=40, weight="700"),
        _text(30, 88, "Локальная обработка документов ЖКХ · «модель предлагает — правило решает» · всё на компьютере",
              size=18, color=_MUTED),
        _text(W - 30, 54, "Лист A1 · 841 × 594 мм", size=16, color=_MUTED, anchor="end"),
        _text(W - 30, 80, "18.12.2026 · цифры в кружках — модули, см. раздел 5",
              size=14, color=_MUTED, anchor="end"),
        _panel1(),
        _panel2(),
        _panel3(),
        _panel4(),
        _panel5(),
        _box(30, 1600, 2324, 56, "Всё на компьютере",
             ["данные не покидают машину · наружу ничего не уходит · ПДн в логи не пишутся · интернет не нужен"],
             accent=_GREEN, tsize=15, lsize=13),
    ]
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" '
        f'viewBox="0 0 {W} {H}">'
        '<defs><marker id="ps-arrow" viewBox="0 0 10 10" refX="9" refY="5" '
        'markerWidth="7" markerHeight="7" orient="auto-start-reverse">'
        f'<path d="M0,0 L10,5 L0,10 z" fill="{_LINE}"/></marker></defs>'
        + "".join(body) + "</svg>"
    )


def build_files(folder) -> tuple[Path, Path]:
    """Сохранить scheme-A1.svg и scheme-A1.pdf в папку."""
    target = Path(folder)
    target.mkdir(parents=True, exist_ok=True)
    svg_path = target / "scheme-A1.svg"
    svg_path.write_text(poster_svg(), encoding="utf-8")
    doc = pymupdf.open(stream=poster_svg().encode("utf-8"), filetype="svg")
    try:
        pdf_bytes = doc.convert_to_pdf()
    finally:
        doc.close()
    pdf_path = target / "scheme-A1.pdf"
    pdf_path.write_bytes(pdf_bytes)
    return svg_path, pdf_path


if __name__ == "__main__":  # pragma: no cover
    root = Path(__file__).resolve().parent
    svg_file, pdf_file = build_files(root / "docs" / "scheme")
    print(svg_file, pdf_file)
