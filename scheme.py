"""Графическая схема работы приложения «Нейро-сотрудник».

Один самодостаточный SVG: блоки, связи и подписи. Без внешних библиотек,
шрифтов и интернета. Вставляется на страницу «Карта сайта» под картой.
"""

from __future__ import annotations

import html

# Палитра под стиль приложения: светлые карточки, синие и бирюзовые акценты.
_W, _H = 1360, 664
_INK = "#16202b"
_MUTED = "#44566c"
_BORDER = "#cfd8e3"
_LINE = "#5b6e84"

_BLUE = "#1f5f9e"
_GREEN = "#2a7f62"
_AMBER = "#b26b00"
_VIOLET = "#6a4c93"

# (x, y, w, h, акцент, заголовок, строки)
_CARDS = [
    (20, 20, 260, 84, _BLUE, "Пользователь",
     ["собственник · УК / ТСЖ"]),
    (330, 20, 760, 84, _BLUE, "Streamlit-интерфейс — 14 страниц",
     ["документ · законы · бланки · расчёт · сверка · заявление",
      "УК · тарифы · сокращения · о приложении · карта сайта"]),
    (20, 150, 300, 96, _GREEN, "Вход документа",
     ["PDF с текстовым слоем · скан · фото",
      "Tesseract · Ollama — необязательны",
      "без них — деградация, не отказ"]),
    (355, 150, 380, 96, _BLUE, "Правила (код)",
     ["поля документа · document_service, doc_fields",
      "трассировка: поле → страница → строка →",
      "фрагмент → правило → итог"]),
    (770, 150, 410, 96, _AMBER, "Проверка кодов",
     ["ИНН · СНИЛС · ОГРН · ОГРНИП · КПП · БИК · ОКУД",
      "контрольные разряды · QR и штрихкоды"]),
    (20, 300, 420, 96, _BLUE, "Нормативная база",
     ["19 пунктов из 8 открытых актов · data/laws/",
      "поиск по смыслу (bge-m3)"]),
    (480, 300, 420, 96, _VIOLET, "Локальная LLM — только формулировки",
     ["Ollama · qwen2.5:3b",
      "ответ → короткий заголовок → ключевые слова"]),
    (955, 300, 385, 96, _AMBER, "Проверка ответа кодом",
     ["ссылка на пункт закона есть",
      "чисел вне базы — 0"]),
    (20, 460, 420, 96, _BLUE, "Расчёт и сверка",
     ["ПП 354 · тарифы · сверка квитанции",
      "расхождение → повод для заявления"]),
    (480, 460, 420, 96, _BLUE, "Конструктор документов",
     ["3 шаблона → DOCX / PDF · номер и дата",
      "журнал · штамп «Черновик»"]),
    (955, 460, 385, 96, _AMBER, "Принцип",
     ["модель предлагает — правило решает",
      "числа, сроки, коды и ссылки — код"]),
]

_FOOTER = (20, 590, 1320, 56, _GREEN,
           "Всё на компьютере: данные не покидают машину · наружу ничего "
           "не уходит · ПДн в логи не пишутся · интернет не нужен")

# Стрелки: (path d, подпись, x подписи, y подписи)
_ARROWS = [
    ("M280,62 H330", "запрос", 286, 54),
    ("M545,104 V150", "документ", 552, 132),
    ("M360,104 V126 H170 V150", "", 0, 0),
    ("M320,198 H355", "", 0, 0),
    ("M735,198 H770", "", 0, 0),
    ("M545,246 V276 H230 V300", "вопрос", 240, 290),
    ("M975,246 V276 H1147 V300", "ссылки", 1090, 290),
    ("M440,348 H480", "пункты", 446, 338),
    ("M900,348 H955", "черновик", 906, 338),
    ("M1147,396 V432 H230 V460", "", 0, 0),
    ("M690,432 V460", "", 0, 0),
]


def _card(x: int, y: int, w: int, h: int, accent: str,
          title: str, lines: list[str]) -> str:
    """Одна карточка: рамка, цветная полоса, заголовок и строки текста."""
    parts = [
        '<g>',
        '<rect x="%d" y="%d" width="%d" height="%d" rx="14" fill="#ffffff" '
        'stroke="%s" stroke-width="2"/>' % (x, y, w, h, _BORDER),
        '<rect x="%d" y="%d" width="7" height="%d" rx="3.5" fill="%s"/>'
        % (x + 8, y + 10, h - 20, accent),
        '<text x="%d" y="%d" font-size="16" font-weight="700" fill="%s">%s</text>'
        % (x + 26, y + 30, _INK, html.escape(title)),
    ]
    for i, line in enumerate(lines):
        parts.append(
            '<text x="%d" y="%d" font-size="13" fill="%s">%s</text>'
            % (x + 26, y + 52 + i * 18, _MUTED, html.escape(line))
        )
    parts.append("</g>")
    return "".join(parts)


def scheme_svg() -> str:
    """Сам SVG-рисунок схемы (для вставки в HTML)."""
    pieces = [
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %d %d" '
        'role="img" aria-label="Схема работы приложения «Нейро-сотрудник»" '
        'style="width:100%%;height:auto;display:block">' % (_W, _H),
        "<defs>"
        '<marker id="ns-arrow" viewBox="0 0 10 10" refX="9" refY="5" '
        'markerWidth="7" markerHeight="7" orient="auto-start-reverse">'
        '<path d="M0,0 L10,5 L0,10 z" fill="%s"/></marker>' % _LINE,
        "</defs>",
        '<rect x="0" y="0" width="%d" height="%d" rx="18" fill="#f4f7fb" '
        'stroke="%s" stroke-width="2"/>' % (_W, _H, _BORDER),
    ]
    for card in _CARDS:
        pieces.append(_card(*card))
    for d, label, lx, ly in _ARROWS:
        pieces.append(
            '<path d="%s" fill="none" stroke="%s" stroke-width="2.5" '
            'marker-end="url(#ns-arrow)"/>' % (d, _LINE)
        )
        if label:
            pieces.append(
                '<text x="%d" y="%d" font-size="11.5" font-style="italic" '
                'fill="%s">%s</text>' % (lx, ly, _LINE, html.escape(label))
            )
    fx, fy, fw, fh, faccent, ftext = _FOOTER
    pieces.append(
        '<g><rect x="%d" y="%d" width="%d" height="%d" rx="14" fill="#ffffff" '
        'stroke="%s" stroke-width="2"/>'
        '<rect x="%d" y="%d" width="7" height="%d" rx="3.5" fill="%s"/>'
        '<text x="%d" y="%d" font-size="15" font-weight="600" fill="%s">%s</text></g>'
        % (fx, fy, fw, fh, _BORDER, fx + 8, fy + 10, fh - 20, faccent,
           fx + 26, fy + 34, _INK, html.escape(ftext))
    )
    pieces.append("</svg>")
    return "".join(pieces)


def scheme_html() -> str:
    """Схема как HTML-блок: стиль + SVG, без внешних ресурсов."""
    return (
        "<style>"
        ".ns-scheme { width: 100%%; max-width: %dpx; margin: 4px auto 0; "
        "font-family: 'Segoe UI', Arial, sans-serif; }"
        ".ns-scheme svg text { font-family: 'Segoe UI', Arial, sans-serif; }"
        "</style>"
        '<div class="ns-scheme">%s</div>' % (_W, scheme_svg())
    )
