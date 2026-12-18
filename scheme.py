"""Подробная графическая схема работы приложения «Нейро-сотрудник».

Панели: дерево страниц и зависимости; поток «Документ»; поток «Законы»;
расчёт, сверка и конструктор; таблица возможностей. Всё — самодостаточный
HTML/SVG без внешних библиотек, шрифтов и интернета.
"""

from __future__ import annotations

import html

_INK = "#16202b"
_MUTED = "#44566c"
_BORDER = "#cfd8e3"
_LINE = "#5b6e84"
_BG = "#f4f7fb"

_BLUE = "#1f5f9e"
_GREEN = "#2a7f62"
_AMBER = "#b26b00"
_VIOLET = "#6a4c93"


def _e(text: str) -> str:
    return html.escape(str(text))


def _box(x: int, y: int, w: int, h: int, title: str, lines=(),
         accent: str = _BLUE, title_size: int = 14.5,
         line_size: int = 12.5, gap: int = 16) -> str:
    """Прямоугольный блок: рамка, цветной акцент, заголовок и строки."""
    parts = [
        f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="12" '
        f'fill="#ffffff" stroke="{_BORDER}" stroke-width="2"/>',
        f'<rect x="{x + 7}" y="{y + 8}" width="6" height="{h - 16}" rx="3" '
        f'fill="{accent}"/>',
        f'<text x="{x + 22}" y="{y + 24}" font-size="{title_size}" '
        f'font-weight="700" fill="{_INK}">{_e(title)}</text>',
    ]
    for i, line in enumerate(lines):
        ty = y + 24 + 18 + i * gap
        parts.append(
            f'<text x="{x + 22}" y="{ty}" font-size="{line_size}" '
            f'fill="{_MUTED}">{_e(line)}</text>'
        )
    return "".join(parts)


def _diamond(cx: int, cy: int, w: int, h: int, lines: list[str],
             accent: str = _AMBER) -> str:
    """Ромб решения: вершины по центру (cx, cy), ширина w, высота h."""
    x1, x2 = cx - w // 2, cx + w // 2
    y1, y2 = cy - h // 2, cy + h // 2
    pts = f"{cx},{y1} {x2},{cy} {cx},{y2} {x1},{cy}"
    out = [f'<polygon points="{pts}" fill="#fff8ea" stroke="{accent}" '
           f'stroke-width="2"/>']
    n = len(lines)
    start = cy - (n - 1) * 8 + 4
    for i, line in enumerate(lines):
        out.append(
            f'<text x="{cx}" y="{start + i * 16}" font-size="12.5" '
            f'font-weight="600" text-anchor="middle" fill="{_INK}">'
            f'{_e(line)}</text>'
        )
    return "".join(out)


def _arrow(mid: str, d: str, dash: bool = False, color: str = _LINE) -> str:
    extra = ' stroke-dasharray="7 5"' if dash else ""
    return (f'<path d="{d}" fill="none" stroke="{color}" stroke-width="2.4"'
            f'{extra} marker-end="url(#{mid})"/>')


def _label(x: int, y: int, text: str, color: str = _LINE) -> str:
    return (f'<text x="{x}" y="{y}" font-size="11.5" font-style="italic" '
            f'fill="{color}">{_e(text)}</text>')


def _svg(w: int, h: int, mid: str, body: str) -> str:
    """Контейнер одного SVG-рисунка с общей подложкой и стрелкой-маркером."""
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" '
        f'role="img" style="width:100%;height:auto;display:block">'
        f'<defs><marker id="{mid}" viewBox="0 0 10 10" refX="9" refY="5" '
        f'markerWidth="7" markerHeight="7" orient="auto-start-reverse">'
        f'<path d="M0,0 L10,5 L0,10 z" fill="{_LINE}"/></marker></defs>'
        f'<rect x="0" y="0" width="{w}" height="{h}" rx="16" fill="{_BG}" '
        f'stroke="{_BORDER}" stroke-width="2"/>{body}</svg>'
    )


def _panel(title: str, subtitle: str, svg: str) -> str:
    return (
        '<div class="ns-panel">'
        f'<div class="ns-panel-title">{_e(title)}</div>'
        f'<div class="ns-panel-sub">{_e(subtitle)}</div>'
        f'{svg}</div>'
    )


# ------------------------------------------------------------------ панель 1
def _pages_panel() -> str:
    """Дерево 14 страниц по ветвям, роли и зависимости между страницами."""
    W, H = 1360, 470
    mid = "ns-arr1"
    b = []

    # Корень дерева.
    b.append(_box(310, 12, 340, 52, "1 · Титульный лист",
                  ["заставка «ВеДОМости», вход и навигация"],
                  accent=_BLUE, title_size=15))
    b.append(_arrow(mid, "M480,64 V92"))
    b.append(f'<path d="M170,92 H790" fill="none" stroke="{_LINE}" stroke-width="2.4"/>')

    branches = [
        (20, 108, "Работа с документами",
         ["2 · Документ — фото/файл → поля, коды, карточка",
          "5 · Бланки приложений — лист A4, PDF/HTML"], _GREEN),
        (470, 108, "3 · Законы",
         ["3 · Законы — 8 документов: карточки и поиск",
          "4 · Закон целиком — читалка, реквизиты"], _BLUE),
        (20, 200, "6 · Собственник",
         ["7 · Расчёт за месяц — ПП 354, тарифы, доп. услуги",
          "8 · Сверка квитанции — поля, арифметика, расхождение",
          "9 · Заявление — конструктор: 3 шаблона → DOCX/PDF"], _BLUE),
        (470, 200, "10 · Управляющая компания",
         ["начисления (7) · квитанции и бланки (5)",
          "обращения жителей (2) · план развития"], _BLUE),
        (20, 308, "11–13 · Справочники",
         ["11 · Тарифы и нормативы — только официальные источники",
          "12 · Сокращения — 54 записи · 13 · О приложении"], _BLUE),
        (470, 308, "14 · Карта сайта",
         ["все 14 страниц + графическая схема работы"], _BLUE),
    ]
    for x, y, title, lines, accent in branches:
        b.append(_box(x, y, 440, 74, title, lines, accent=accent, title_size=14))
    # Подводки от корня к шести ветвям.
    for x in (240, 690):
        b.append(_arrow(mid, f"M{x},92 V108"))
    for x in (240, 690):
        b.append(_arrow(mid, f"M{x},182 V200"))
    for x in (240, 690):
        b.append(_arrow(mid, f"M{x},274 V308"))

    # Легенда ролей.
    b.append(_label(20, 404, "Роли: • — общее для всех · С — собственник (6–9) · УК — управляющая компания (10)"))
    b.append(_label(20, 428, "Все страницы открываются по адресу ?page=<ключ>; кнопка «← Карта сайта» есть на каждой."))
    b.append(_label(20, 452, "Ключи: home · doc · laws · law · blanks · owner · calc · check · claim · uk · tariffs · glossary · about · map"))

    # Правая колонка: зависимости между страницами.
    rx = 920
    b.append(f'<rect x="{rx}" y="12" width="420" height="430" rx="12" fill="#ffffff" stroke="{_BORDER}" stroke-width="2"/>')
    b.append(f'<text x="{rx + 16}" y="42" font-size="14.5" font-weight="700" fill="{_INK}">Зависимости между страницами</text>')
    deps = [
        "3 Законы → 5 Бланки — листы из приложений закона",
        "3 Законы → ответ по норме: ссылка на пункт",
        "11 Тарифы → 7 Расчёт — только официальные тарифы",
        "7 Расчёт + 2 Документ → 8 Сверка квитанции",
        "8 Сверка → 9 Заявление — расхождение = повод",
        "2 Документ → 9 Заявление — последний разбор",
        "12 Сокращения → 2 Документ — расшифровки",
        "10 УК → 7 Расчёт · 5 Бланки · 2 Обращения",
        "14 Карта сайта → все 14 страниц и схема",
    ]
    for i, line in enumerate(deps):
        b.append(f'<text x="{rx + 16}" y="{72 + i * 34}" font-size="12.5" fill="{_MUTED}">{_e(line)}</text>')

    return _panel(
        "1. Streamlit-интерфейс: дерево страниц, роли и зависимости",
        "Сверху — заставка, от неё шесть ветвей и 14 страниц. Справа — что откуда берёт данные.",
        _svg(W, H, mid, "".join(b)),
    )


# ------------------------------------------------------------------ панель 2
def _document_panel() -> str:
    """Поток «Документ»: файл → текст → правила → проверки → карточка."""
    W, H = 1360, 700
    mid = "ns-arr2"
    b = []

    b.append(_box(20, 24, 190, 64, "Файл", ["PDF · скан · фото"], accent=_BLUE))
    b.append(_arrow(mid, "M210,56 H230"))
    b.append(_diamond(330, 56, 200, 92, ["Текст PDF есть?"]))
    b.append(_arrow(mid, "M430,56 H470"))
    b.append(_label(436, 46, "да"))
    b.append(_box(470, 24, 200, 64, "Текст из PDF", ["PyMuPDF: страницы, текст"], accent=_GREEN))
    b.append(_arrow(mid, "M330,102 V150"))
    b.append(_label(338, 128, "нет"))
    b.append(_diamond(330, 196, 200, 92, ["Tesseract есть?"]))
    b.append(_arrow(mid, "M430,196 H470"))
    b.append(_label(436, 186, "да"))
    b.append(_box(470, 164, 200, 64, "OCR", ["Tesseract · 4 поворота"], accent=_GREEN))
    b.append(_arrow(mid, "M330,242 V288"))
    b.append(_label(338, 268, "нет"))
    b.append(_box(470, 288, 200, 64, "Деградация", ["только текст PDF + сообщение"], accent=_AMBER))

    # Сходятся к «Правилам».
    b.append(f'<path d="M670,56 H700 V130" fill="none" stroke="{_LINE}" stroke-width="2.4"/>')
    b.append(f'<path d="M670,196 H700 V130" fill="none" stroke="{_LINE}" stroke-width="2.4"/>')
    b.append(_arrow(mid, "M700,130 H730"))
    b.append(_box(730, 88, 240, 84, "Правила (код)",
                  ["doc_fields · document_service", "трассировка: страница → строка →", "фрагмент → правило → итог"],
                  accent=_BLUE))

    # Проверка кодов.
    b.append(_arrow(mid, "M970,130 H1020"))
    b.append(_diamond(1120, 130, 200, 92, ["Коды верны?"]))
    b.append(_arrow(mid, "M1120,176 V210"))
    b.append(f'<path d="M1015,210 H1225" fill="none" stroke="{_LINE}" stroke-width="2.4"/>')
    b.append(_arrow(mid, "M1015,210 V232"))
    b.append(_arrow(mid, "M1225,210 V232"))
    b.append(_box(925, 232, 180, 56, "да — проверено", ["→ в трассировку"], accent=_GREEN))
    b.append(_box(1115, 232, 225, 56, "нет — причина", ["разряд / формат / ОКУД"], accent=_AMBER))

    # Шина к трём проверкам.
    b.append(f'<path d="M850,172 V270 H330 M850,270 H1120" fill="none" stroke="{_LINE}" stroke-width="2.4"/>')
    for cx in (330, 800, 1120):
        b.append(_arrow(mid, f"M{cx},270 V344"))

    b.append(_diamond(330, 390, 220, 92, ["QR / штрихкод", "найден?"]))
    b.append(_arrow(mid, "M330,436 V468"))
    b.append(f'<path d="M235,468 H435" fill="none" stroke="{_LINE}" stroke-width="2.4"/>')
    b.append(_arrow(mid, "M235,468 V492"))
    b.append(_arrow(mid, "M435,468 V492"))
    b.append(_box(130, 492, 210, 60, "да", ["zxing: реквизиты в карточку"], accent=_GREEN))
    b.append(_box(350, 492, 170, 60, "нет", ["пропуск"], accent=_AMBER))

    b.append(_diamond(800, 390, 220, 92, ["Таблица по", "линиям?"]))
    b.append(_arrow(mid, "M800,436 V468"))
    b.append(f'<path d="M710,468 H915" fill="none" stroke="{_LINE}" stroke-width="2.4"/>')
    b.append(_arrow(mid, "M710,468 V492"))
    b.append(_arrow(mid, "M915,468 V492"))
    b.append(_box(600, 492, 220, 60, "да", ["сетка → клетки → CSV"], accent=_GREEN))
    b.append(_box(830, 492, 170, 60, "нет", ["пропуск"], accent=_AMBER))

    b.append(_diamond(1120, 390, 220, 92, ["Тип документа", "определён?"]))
    b.append(_arrow(mid, "M1120,436 V492"))
    b.append(_box(990, 492, 240, 60, "акт · заявление", ["квитанция · иное"], accent=_BLUE))

    # Итоговая карточка.
    b.append(_box(140, 590, 1090, 76, "Карточка документа на экране «Документ»",
                  ["поля + трассировка + проверенные коды + QR/штрихкод + таблица",
                   "кнопка «Собрать документ из этого разбора» → Конструктор (9 Заявление)"],
                  accent=_BLUE, title_size=15))
    b.append(_arrow(mid, "M720,552 V590"))

    return _panel(
        "2. Поток «Документ»: от файла до карточки",
        "Ромбы — решения и ветвления; цветной ромб — проверка, результат которой виден в трассировке.",
        _svg(W, H, mid, "".join(b)),
    )


# ------------------------------------------------------------------ панель 3
def _laws_panel() -> str:
    """Поток «Законы»: вопрос → поиск → LLM → проверка кодом → ответ."""
    W, H = 1360, 790
    mid = "ns-arr3"
    b = []
    cx = 470

    b.append(_box(300, 12, 340, 56, "Вопрос пользователя", ["свободный текст"], accent=_BLUE, title_size=14.5))
    b.append(_arrow(mid, f"M{cx},68 V90"))
    b.append(_box(270, 90, 400, 62, "Поиск по базе", ["19 пунктов из 8 открытых актов · bge-m3 · кэш в памяти"],
                  accent=_BLUE, title_size=14.5))
    b.append(_arrow(mid, f"M{cx},152 V170"))
    b.append(_diamond(cx, 222, 260, 96, ["Пункты найдены?"]))
    b.append(_arrow(mid, f"M{cx + 130},222 H760"))
    b.append(_label(cx + 138, 212, "нет"))
    b.append(_box(760, 192, 420, 60, "Честный отказ", ["«в базе нет ответа» — без выдумок"],
                  accent=_AMBER, title_size=14))
    b.append(_arrow(mid, f"M{cx},270 V300"))
    b.append(_label(cx + 8, 290, "да"))
    b.append(_diamond(cx, 352, 260, 96, ["Ollama доступна?"]))
    b.append(_arrow(mid, f"M{cx + 130},352 H760"))
    b.append(_label(cx + 138, 342, "нет"))
    b.append(_box(760, 322, 420, 60, "Без модели", ["найденные пункты показать без формулировки"],
                  accent=_GREEN, title_size=14))
    b.append(_arrow(mid, f"M{cx},400 V430"))
    b.append(_label(cx + 8, 420, "да"))
    b.append(_box(270, 430, 400, 66, "Локальная LLM · qwen2.5:3b",
                  ["3 вызова: ответ → заголовок → ключевые слова", "числа и ссылки не меняет"],
                  accent=_VIOLET, title_size=14.5))
    b.append(_arrow(mid, f"M{cx},496 V520"))
    b.append(_diamond(cx, 572, 280, 96, ["Ссылка на пункт есть?"]))
    b.append(_arrow(mid, f"M{cx + 140},572 H760"))
    b.append(_label(cx + 148, 562, "нет"))
    b.append(_box(760, 542, 480, 60, "Предупреждение", ["ссылка не подтверждена — на экран"],
                  accent=_AMBER, title_size=14))
    b.append(_arrow(mid, f"M{cx},620 V628"))
    b.append(_label(cx + 8, 642, "да"))
    b.append(_diamond(cx, 664, 260, 76, ["Чисел вне базы — 0?"]))
    b.append(_arrow(mid, f"M{cx + 130},664 H760"))
    b.append(_label(cx + 138, 654, "нет"))
    b.append(_box(760, 634, 480, 60, "Предупреждение", ["число вне базы выделяется на экране"],
                  accent=_AMBER, title_size=14))
    b.append(_arrow(mid, f"M{cx},702 V714"))
    b.append(_label(cx + 8, 716, "да"))
    b.append(_box(250, 716, 440, 56, "Ответ с проверяемой ссылкой",
                  ["ссылка на пункт + 0 чисел вне базы → на экран"],
                  accent=_GREEN, title_size=14.5))

    return _panel(
        "3. Поток «Законы»: ответ с проверяемой ссылкой",
        "Модель получает только найденные пункты; ссылку и числа проверяет код. Ромбы — точки отказа.",
        _svg(W, H, mid, "".join(b)),
    )


# ------------------------------------------------------------------ панель 4
def _calc_docs_panel() -> str:
    """Расчёт, сверка квитанции и конструктор документов."""
    W, H = 1360, 430
    mid = "ns-arr4"
    b = []

    b.append(_box(20, 16, 250, 60, "11 · Тарифы", ["официальные источники"], accent=_BLUE))
    b.append(_arrow(mid, "M270,46 H300"))
    b.append(_box(300, 12, 300, 64, "7 · Расчёт за месяц",
                  ["ПП 354 · объём × тариф", "доп. услуги — отдельный столбец"], accent=_BLUE))
    b.append(_arrow(mid, "M600,44 H640"))
    b.append(_box(640, 12, 300, 64, "8 · Сверка квитанции",
                  ["поля квитанции (receipt) против расчёта", "каждая услуга: ± 2 копейки"], accent=_BLUE))
    b.append(_arrow(mid, "M940,44 H1020"))
    b.append(_diamond(1140, 44, 240, 72, ["Расхождение > 2 коп?"]))
    b.append(_arrow(mid, "M1140,80 V106"))
    b.append(f'<path d="M1040,106 H1240" fill="none" stroke="{_LINE}" stroke-width="2.4"/>')
    b.append(_arrow(mid, "M1040,106 V122"))
    b.append(_arrow(mid, "M1240,106 V122"))
    b.append(_box(950, 122, 180, 56, "да", ["повод для заявления"], accent=_GREEN))
    b.append(_box(1150, 122, 190, 56, "нет", ["сходится"], accent=_GREEN))
    b.append(_arrow(mid, "M790,76 V196 H200 V220"))
    b.append(_label(600, 188, "расхождение → заявление"))

    b.append(_box(20, 220, 360, 68, "9 · Заявление — конструктор",
                  ["3 шаблона: акт осмотра, предписание,", "ответ на обращение · из разбора и расчёта"],
                  accent=_VIOLET, title_size=14.5))
    b.append(_arrow(mid, "M380,254 H430"))
    b.append(_diamond(540, 254, 220, 92, ["Все поля", "заполнены?"]))
    b.append(_arrow(mid, "M540,300 V340"))
    b.append(_box(390, 340, 300, 56, "нет → подсветка",
                  ["«[не заполнено]» видно сотруднику"], accent=_AMBER, title_size=14))
    b.append(_arrow(mid, "M650,254 H700"))
    b.append(_label(656, 244, "да"))
    b.append(_box(700, 220, 250, 68, "Сборка документа",
                  ["DOCX и PDF · номер и дата", "номер растёт по журналу"], accent=_BLUE, title_size=14.5))
    b.append(_arrow(mid, "M950,254 H990"))
    b.append(_box(990, 220, 300, 68, "Журнал документов",
                  ["data/journal: номер, шаблон, дата", "значения полей не пишутся"], accent=_BLUE, title_size=14.5))
    b.append(_arrow(mid, "M1140,288 V322"))
    b.append(_box(940, 322, 390, 62, "Штамп на каждом результате",
                  ["«Черновик. Требует проверки сотрудником.» → подписывает человек"],
                  accent=_AMBER, title_size=14.5))

    return _panel(
        "4. Расчёт, сверка квитанции и конструктор документов",
        "Ромбы — условия; результат конструктора — всегда черновик, подпись за сотрудником.",
        _svg(W, H, mid, "".join(b)),
    )


# ------------------------------------------------------------------ панель 5
def _capabilities_html() -> str:
    rows = [
        ("1", "Титульный лист", "вход, заставка «ВеДОМости», разделы, карта справа",
         "design/титул-заставка-2.html, sitemap.py"),
        ("2", "Документ", "PDF/скан/фото → поля, трассировка, коды (ИНН…ОКУД), QR/штрихкоды, таблица → CSV, карточка документа",
         "doc_fields, document_service, codes, table_grid, recognition"),
        ("3", "Законы", "8 документов: карточки, поиск, титул, бланки; ответ со ссылкой на пункт",
         "core, laws, reader"),
        ("4", "Закон целиком", "читалка: оглавление, текст, реквизиты",
         "reader, laws"),
        ("5", "Бланки приложений", "лист A4 из приложения закона — PDF или HTML",
         "blanks"),
        ("6", "Собственник", "обзор: расчёт, сверка, заявление",
         "app.py"),
        ("7", "Расчёт за месяц", "ПП 354: объём × тариф; дополнительные услуги отдельным столбцом",
         "core, receipt"),
        ("8", "Сверка квитанции", "фото/файл → поля → арифметика → расхождения → повод для заявления",
         "receipt"),
        ("9", "Заявление", "конструктор: 3 шаблона → DOCX/PDF, номер, дата, журнал, штамп «Черновик»",
         "docgen, services/act_service"),
        ("10", "Управляющая компания", "начисления, квитанции и бланки, обращения жителей, план развития",
         "app.py, docgen"),
        ("11", "Тарифы и нормативы", "только официальные источники со ссылками",
         "data, laws"),
        ("12", "Сокращения", "библиотека сокращений и расшифровок",
         "glossary"),
        ("13", "О приложении", "как устроено, достоверность базы, объёмы, границы",
         "app.py"),
        ("14", "Карта сайта", "все 14 страниц + графическая схема работы приложения",
         "sitemap.py, scheme.py"),
    ]
    html_rows = "".join(
        f"<tr><td>{n}</td><td><b>{_e(name)}</b></td><td>{_e(what)}</td><td>{_e(mods)}</td></tr>"
        for n, name, what, mods in rows
    )
    return (
        '<div class="ns-principle"><b>Принцип:</b> модель предлагает — правило решает; '
        "числа, сроки, коды и нормативные ссылки проверяет код.</div>"
        '<table class="ns-cap"><thead><tr>'
        "<th>№</th><th>Страница</th><th>Что умеет</th><th>Модули</th>"
        "</tr></thead><tbody>" + html_rows + "</tbody></table>"
    )


def scheme_html() -> str:
    """Все панели схемы одним HTML-блоком: стиль + SVG + таблица возможностей."""
    style = (
        "<style>"
        ".ns-scheme { width: 100%; max-width: 1360px; margin: 6px auto 0; "
        "font-family: 'Segoe UI', Arial, sans-serif; color: #16202b; }"
        ".ns-scheme svg text { font-family: 'Segoe UI', Arial, sans-serif; }"
        ".ns-panel { margin: 0 0 22px; }"
        ".ns-panel-title { font-size: 20px; font-weight: 700; color: #16202b; margin: 16px 0 2px; }"
        ".ns-panel-sub { font-size: 13px; color: #44566c; margin: 0 0 8px; }"
        ".ns-principle { margin: 8px 0; padding: 10px 14px; background: #fff8ea; "
        "border: 1px solid #e3c58a; border-radius: 10px; font-size: 14px; }"
        ".ns-cap { width: 100%; border-collapse: collapse; font-size: 13px; margin-top: 6px; }"
        ".ns-cap th { background: #e8eef6; color: #16202b; text-align: left; padding: 8px 10px; "
        "border: 1px solid #cfd8e3; font-size: 13.5px; }"
        ".ns-cap td { padding: 7px 10px; border: 1px solid #cfd8e3; vertical-align: top; }"
        ".ns-cap tr:nth-child(even) td { background: #f7fafd; }"
        "</style>"
    )
    footer = _box(
        0, 0, 1360, 56, "Всё на компьютере",
        ["данные не покидают машину · наружу ничего не уходит · ПДн в логи не пишутся · интернет не нужен"],
        accent=_GREEN, title_size=14.5, line_size=13,
    )
    footer_svg = _svg(1360, 66, "ns-arr0", f'<g transform="translate(0,4)">{footer}</g>')
    return (
        style
        + '<div class="ns-scheme">'
        + _pages_panel()
        + _document_panel()
        + _laws_panel()
        + _calc_docs_panel()
        + _panel("5. Возможности по страницам",
                 "Что умеет каждая страница и какие модули за это отвечают.",
                 _capabilities_html() + footer_svg)
        + "</div>"
    )


if __name__ == "__main__":  # pragma: no cover
    print(len(scheme_html()))
