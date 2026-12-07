# -*- coding: utf-8 -*-
r"""BLANKS — приложения закона как чистые бланки на листе A4 + скачивание (29.11.2026).

Слово пользователя: «таблицы из приложений должны выглядеть как печатные формы» и
«при скачивании не должно быть фразы "в этом приложении нет таблицы" — только нужный текст».

Что делает:
  * разбирает текст закона на приложения (номер, заголовок, таблицы, обычный текст, примечания);
  * печатает каждое приложение листом A4 (рамка, шапка, тонкие линии);
  * отдаёт **один** бланк на скачивание: PDF (pymupdf) и HTML — без служебных фраз и панелей.

Ничего не выдумывает: только текст закона из `data/laws/<файл>`.
"""
import html
import os
import re

MODULE_DIR = os.path.dirname(os.path.abspath(__file__))
LAWS_DIR = os.path.join(MODULE_DIR, "data", "laws")

APPENDIX_START = re.compile(
    r'(?i)^\s*"?\s*приложение\s*(?:N|№)\s*(\d+(?:\(?\d\)?)?)(?:\s+(\d)\b)?')
TABLE, TABLE_END = "[таблица]", "[конец таблицы]"
NOTE = re.compile(r"(?i)^\s*(примечани|сведения заполняются)")
# В PDF заголовок идёт капсом и может стоять не с начала строки
APPENDIX_START_PDF = re.compile(r"(?i)ПРИЛОЖЕНИЕ\s*(?:N|№)\s*(\d+(?:\.\d+)?)")
# Следы сайтов-источников в PDF (реклама правовых баз) — в бланк не попадают
NOISE_CONTEXT = re.compile(r"(?i)(надежн\w+ правов\w+ поддержк|консультантплюс|consultant\.ru|"
                            r"документ предоставлен|гарант\.ру|garant\.ru|www\.\w+\.ru)")
EMPTY_ROWS = 8            # сколько пустых строк дорисовать бланку без данных
TEXT_LIMIT = 160         # сколько строк обычного текста брать из приложения


# ------------------------------------------------------------------------------ разбор приложения
def _escape(text):
    return html.escape(str(text or ""))


def read_lines(entry):
    """Строки текста закона (для pdf-сканов приложений нет — там нет текстового слоя)."""
    path_2 = os.path.join(LAWS_DIR, entry["file"])
    if not os.path.exists(path_2):
        return []
    with open(path_2, encoding="utf-8", errors="replace") as handle:
        return handle.read().splitlines()


def _cells(line):
    return [cell.strip() for cell in line.split("|")]


def _is_blank_row(cells):
    return all(not cell for cell in cells)


def _appendix_number(match):
    """«Приложение № 1 1» в тексте — это приложение № 1(1); «№ 3» — просто 3."""
    number_2, extra = match.group(1), match.group(2)
    if extra and not any(sign in number_2 for sign in "()"):
        return "%s(%s)" % (number_2, extra)
    return number_2


def _join_continuation(rows):
    """Склеить строки-продолжения: пустая первая клетка → дописать в предыдущую строку."""
    joined = []
    for cells in rows:
        if not cells or _is_blank_row(cells):
            continue
        if joined and not cells[0]:
            previous_items = joined[-1]
            for index, cell in enumerate(cells):
                if not cell:
                    continue
                while len(previous_items) <= index:
                    previous_items.append("")
                previous_items[index] = (previous_items[index] + " " + cell).strip()
            continue
        joined.append(list(cells))
    return joined


def _split_header(rows):
    """Отделить шапку от данных.

    * шапка — первая строка;
    * если вторая строка «дырявая» (есть пустые клетки) или шире первой — это нижняя
      строка шапки с подколонками (как «Отметка об исполнении» → «дата», «расписка»);
    * строка вида «1|2|3|4» — не шапка, а нумерация колонок: остаётся в данных.
    """
    if not rows:
        return [], []
    top = rows[0]
    if len(rows) > 1:
        bottom = rows[1]
        non_empty = [cell for cell in bottom if cell]
        digits_only_flag = bool(non_empty) and all(re.fullmatch(r"\d{1,3}", cell)
                                              for cell in non_empty)
        if not digits_only_flag and (any(not cell for cell in bottom) or len(bottom) > len(top)):
            return [top, bottom], rows[2:]
    return [top], rows[1:]


_PARSE_CACHE = {}


def parse_appendices(entry):
    """Все приложения документа: из текста, а если там их нет — из PDF-скана.

    Результат запоминается: за один показ страницы приложения запрашиваются по 5–6 раз,
    а разбор текста и PDF дорогой. Ключ — сам файл: содержимое в комплекте не меняется.
    """
    key = (entry.get("file"), entry.get("kind"), entry.get("scan"))
    if key in _PARSE_CACHE:
        return _PARSE_CACHE[key]
    appendices = parse_appendices_text(entry)
    if not appendices:
        appendices = parse_appendices_pdf(entry)
    _PARSE_CACHE[key] = appendices
    return appendices


def parse_appendices_pdf(entry):
    """Приложения из PDF-скана: страница с «ПРИЛОЖЕНИЕ № N» начинает приложение.

    Таблицы берём встроенным распознаванием pymupdf (find_tables) — так клетки остаются
    клетками, а не строкой текста. Если распознавания нет, страница идёт текстом.
    """
    name = entry.get("scan") or (entry.get("file") if str(entry.get("file", "")).endswith(".pdf")
                                else "")
    if not name:
        return []
    path_2 = os.path.join(LAWS_DIR, name)
    if not os.path.exists(path_2):
        return []
    try:
        import pymupdf                        # noqa: PLC0415
    except Exception:      # noqa: BLE001
        return []
    document = pymupdf.open(path_2)
    pages = []
    for number_2, page in enumerate(document, 1):
        text_2 = page.get_text() or ""
        headers = APPENDIX_START_PDF.findall(text_2)
        tables_2 = []
        try:
            for table in page.find_tables().tables:
                data = [[(cell_2 or "").strip() for cell_2 in line_2]
                          for line_2 in table.extract()]
                if any(any(cell_2 for cell_2 in line_2) for line_2 in data):
                    tables_2.append(data)
        except Exception:      # noqa: BLE001 — распознавание таблиц не удалось: страница текстом
            tables_2 = []
        pages.append({"page": number_2, "text": text_2, "heads": headers, "tables": tables_2})
    document.close()

    appendices, current, seen_items = [], None, {}
    for page in pages:
        appendix_no = page["heads"][0] if page["heads"] else None
        if appendix_no and (current is None or current["number"] != appendix_no):
            # в одном приказе бывает два приложения с одним номером (к Правилам и к Порядку):
            # второй получает в номер страницу, чтобы выбор в списке не путался
            number_2 = appendix_no
            seen_items[appendix_no] = seen_items.get(appendix_no, 0) + 1
            if seen_items[appendix_no] > 1:
                number_2 = "%s (стр. %d)" % (appendix_no, page["page"])
            title = ["Приложение № %s" % number_2]
            # название берём из строк ПОСЛЕ заголовка, а не с начала страницы
            found = APPENDIX_START_PDF.search(page["text"])
            start = page["text"].find(found.group(0)) if found else 0
            lines_after = [line_2.strip() for line_2 in page["text"][start:].splitlines()
                            if line_2.strip()][1:]
            noise = re.compile(r"(?i)(зарегистрирован|министерств\w* юстиции|^\d+$|^-+$|<1>|"
                               r"^приложение\s*(?:N|№)|надежн\w+ правов\w+ поддержк|"
                               r"консультантплюс|consultant|^от\s+\d{1,2}\s+\w+\s+\d{4}\s*г\.\s*N|"
                               r"^страница\s+\d+\s+из\s+\d+|^приказ\s+\w+\s+росси\w*\s+от\s+[\d.]+|"
                               r"^к\s+(?:приказу|порядку|правилам|постановлению))")
            WORD_TITLE = re.compile(r"(?i)(ФОРМА|ПОРЯДОК|ПРАВИЛА|ПЕРЕЧЕНЬ|ЖУРНАЛ|ПАСПОРТ|"
                                        r"АКТ|ГРАФИК|СХЕМА|ТРЕБОВАНИЯ|ПЕРИОДИЧНОСТЬ|НОРМАТИВ|"
                                        r"РАСЧЕТ|УСЛОВИЯ|СПИСОК|ОПИСЬ|ЗАКЛЮЧЕНИЕ|ПРОТОКОЛ)")
            started = False
            for line_2 in lines_after:
                if noise.search(line_2):
                    continue
                letters = [symbol for symbol in line_2 if symbol.isalpha()]
                capitals = [symbol for symbol in letters if symbol.isupper()]
                loud = bool(letters) and len(capitals) / len(letters) > 0.7
                if not started and not (WORD_TITLE.search(line_2) or loud):
                    continue
                started = True
                title.append(line_2)
                if len(title) >= 5:
                    break
            current = {"number": number_2, "line": page["page"],
                       "heading": title, "blocks": [], "tables": [], "notes": [],
                       "source": "pdf", "pages": [page["page"]]}
            appendices.append(current)
        if current is None:
            continue
        current["pages"].append(page["page"])
        for table in page["tables"]:
            current["tables"].append(table)
            current["blocks"].append(("table", table))
        rest = [line_2.strip() for line_2 in page["text"].splitlines() if line_2.strip()]
        # следы сайта-источника в PDF (Консультант и подобные) в бланк не берём
        rest = [line_2 for line_2 in rest if not NOISE_CONTEXT.search(line_2)]
        taken = sum(len(part) for kind, part in current["blocks"] if kind == "text")
        if rest and not page["tables"] and taken < TEXT_LIMIT:
            current["blocks"].append(("text", rest[:max(1, TEXT_LIMIT - taken)]))
    return appendices


def parse_appendices_text(entry):
    """Все приложения закона.

    Возвращает список словарей:
        number, line, heading (строки заголовка), blocks (таблицы и текст по порядку),
        tables (только таблицы), notes (примечания).
    """
    lines_2 = read_lines(entry)
    appendices = []
    line_no = 0
    while line_no < len(lines_2):
        match_2 = APPENDIX_START.match(lines_2[line_no])
        if not match_2:
            line_no += 1
            continue
        start, number_2 = line_no, _appendix_number(match_2)
        title = [lines_2[line_no].strip()]
        line_no += 1
        while (line_no < len(lines_2) and lines_2[line_no].strip() != TABLE
               and not APPENDIX_START.match(lines_2[line_no])
               and len(title) < 10):
            line_2 = lines_2[line_no].strip()
            if line_2:
                title.append(line_2)
            line_no += 1
        tables_2, blocks, buffer = [], [], []
        text_taken = 0
        while line_no < len(lines_2) and not APPENDIX_START.match(lines_2[line_no]):
            line_2 = lines_2[line_no]
            if line_2.strip() == TABLE:
                if buffer:
                    blocks.append(("text", list(buffer)))
                    buffer.clear()
                line_no += 1
                rows = []
                while (line_no < len(lines_2)
                       and lines_2[line_no].strip() != TABLE_END
                       and not APPENDIX_START.match(lines_2[line_no])):
                    if lines_2[line_no].strip():
                        rows.append(_cells(lines_2[line_no]))
                    else:
                        break
                    line_no += 1
                if line_no < len(lines_2) and lines_2[line_no].strip() == TABLE_END:
                    line_no += 1
                if rows:
                    tables_2.append(rows)
                    blocks.append(("table", rows))
                continue
            line_2 = line_2.strip()
            if line_2:
                if text_taken < TEXT_LIMIT:
                    buffer.append(line_2)
                    text_taken += 1
            elif buffer:
                blocks.append(("text", list(buffer)))
                buffer.clear()
            line_no += 1
        if buffer:
            blocks.append(("text", list(buffer)))
        notes = [line_2 for kind, part in blocks if kind == "text" for line_2 in part
                      if NOTE.match(line_2)][:6]
        appendices.append({"number": number_2, "line": start + 1, "heading": title,
                           "blocks": blocks, "tables": tables_2, "notes": notes})
    return appendices


def appendix_list(entry):
    """Короткий список приложений для выбора: номер, заголовок, есть ли таблица."""
    listing = []
    for appendix_2 in parse_appendices(entry):
        title = [line_2 for line_2 in appendix_2["heading"][1:]
                     if not line_2.lower().startswith("приложение")]
        # «к приказу …» — это не название, а ссылка на документ: показываем её в конце
        links = [line_2 for line_2 in title
                  if line_2.lower().startswith(("к приказу", "к порядку", "к правилам"))]
        others = [line_2 for line_2 in title if line_2 not in links]
        title = others + links
        title_name = " ".join(title[:3]).strip() or "без названия"
        title_name = re.sub(r"\s+", " ", title_name)
        listing.append({"number": appendix_2["number"], "title": title_name[:110],
                       "has_table": bool(appendix_2["tables"]),
                       "tables": len(appendix_2["tables"])})
    return listing


def find_appendix(entry, number):
    """Приложение по номеру («3», «1(1)»)."""
    for appendix_2 in parse_appendices(entry):
        if appendix_2["number"] == str(number).strip():
            return appendix_2
    return None


# ------------------------------------------------------------------------------ лист A4
def _header_html(rows):
    """Шапка: одна строка — как есть; две — верхняя «растёт» вправо, нижняя даёт подколонки."""
    if not rows:
        return ""
    width_2 = max(len(row) for row in rows)
    if len(rows) == 1:
        cells = rows[0]
        html_cells = "".join("<th>%s</th>" % _escape(cell) for cell in cells)
        if len(cells) < width_2:
            html_cells += "<th></th>" * (width_2 - len(cells))
        return "<thead><tr>%s</tr></thead>" % html_cells

    top, bottom = rows[0], rows[-1]
    width_2 = max(len(top), len(bottom))
    pieces = []
    for index, cell in enumerate(top):
        extra_items = width_2 - len(top)
        if index == len(top) - 1 and extra_items > 0:
            pieces.append('<th colspan="%d" rowspan="2">%s</th>'
                         % (extra_items + 1, _escape(cell)))
        else:
            pieces.append('<th rowspan="2">%s</th>' % _escape(cell))
    top_html = "".join(pieces)
    non_empty = [cell for cell in bottom if cell]
    if non_empty and len(bottom) > len(non_empty):
        bottom = bottom[len(bottom) - len(non_empty):]
    bottom_html = "".join("<th>%s</th>" % _escape(cell) for cell in bottom)
    return "<thead><tr>%s</tr><tr>%s</tr></thead>" % (top_html, bottom_html)


def _body_html(rows, width):
    pieces = []
    for cells in rows:
        html_cells = "".join("<td>%s</td>" % _escape(cell) for cell in cells)
        if len(cells) < width:
            html_cells += "<td></td>" * (width - len(cells))
        pieces.append("<tr>%s</tr>" % html_cells)
    return "<tbody>%s</tbody>" % "".join(pieces)


def _table_html(rows, blank_marker="форма"):
    width_2 = max((len(row) for row in rows), default=0) or 1
    header, data = _split_header(rows)
    data = _join_continuation(data)
    head = _header_html(header)
    if data:
        body, label = _body_html(data, width_2), ""
    else:
        body = "<tbody>%s</tbody>" % "".join(
            "<tr>%s</tr>" % ("<td>&nbsp;</td>" * width_2) for _ in range(EMPTY_ROWS))
        label = ('<p class="blank-note">бланк: %s — строки пустые для заполнения</p>'
                   % _escape(blank_marker))
    return '<table class="form">%s%s</table>%s' % (head, body, label)


def _text_html(lines, css_class="text"):
    return "".join('<p class="%s">%s</p>' % (css_class, _escape(line_2)) for line_2 in lines)


def blank_page(entry, appendix):
    """Один лист A4: номер приложения, заголовок, таблицы и текст, примечания."""
    title = [line_2 for line_2 in appendix["heading"]
                 if not line_2.lower().startswith("приложение")]
    mark = ""
    if title and title[0].startswith("("):
        mark = '<div class="note-mark">%s</div>' % _escape(title.pop(0))
    title_name = "<br>".join(_escape(line_2) for line_2 in title[:4])
    content = []
    for kind, part in appendix["blocks"]:
        if kind == "table":
            content.append(_table_html(part, "журнал"))
        else:
            content.append(_text_html(part))
    return ('<div class="sheet">'
            '<div class="sheet-head"><div class="appendix">Приложение № %s</div>%s</div>'
            '<h2>%s</h2>%s'
            '<div class="sheet-foot"><span>%s</span><span>приложение № %s</span></div>'
            '</div>'
            % (_escape(appendix["number"]), mark, title_name, "".join(content),
               _escape(entry.get("short", "")), _escape(appendix["number"])))


# ------------------------------------------------------------------------------ оформление
STYLE = """
* { box-sizing: border-box; }
body { margin: 0; background: #eceff3; font-family: "PT Serif", "Times New Roman", serif;
       color: #1c1f24; }
.wrap { padding: 18px; display: flex; flex-direction: column; gap: 18px; align-items: center; }
.sheet { width: 794px; min-height: 1123px; background: #fff; padding: 46px 52px 40px;
         border: 1px solid #c9d2dd; box-shadow: 0 6px 18px rgba(20,40,70,.12);
         position: relative; }
.sheet-head { display: flex; justify-content: space-between; align-items: baseline;
              font-size: 13px; }
.appendix { text-align: right; font-weight: 700; }
.note-mark { color: #57606a; font-style: italic; }
h2 { font-size: 17px; letter-spacing: .4px; text-align: center; text-transform: uppercase;
     margin: 14px 0 18px; line-height: 1.35; }
table.form { width: 100%; border-collapse: collapse; font-size: 13.5px; margin-bottom: 12px; }
table.form th, table.form td { border: 1px solid #2b3138; padding: 4px 5px; vertical-align: top;
     line-height: 1.3; }
table.form thead th { background: #eef2f7; font-weight: 700; text-align: center; }
table.form td:first-child { text-align: left; }
p.text { font-size: 13.5px; line-height: 1.4; margin: 0 0 5px; text-align: justify; }
p.blank-note { font-size: 10.5px; color: #57606a; font-style: italic; margin: -6px 0 12px; }
p.note { font-size: 12.5px; line-height: 1.35; margin: 4px 0; }
.sheet-foot { position: absolute; bottom: 22px; left: 52px; right: 52px; font-size: 10.5px;
              color: #6b7785; border-top: 1px solid #d5dde6; padding-top: 6px; display: flex;
              justify-content: space-between; }
.bar { position: sticky; top: 0; background: #fff; border-bottom: 1px solid #cfd8e3;
       padding: 8px 18px; font-size: 12px; display: flex; gap: 12px; align-items: center;
       z-index: 3; }
.bar button { font-size: 12px; padding: 3px 10px; }
@media print { body { background: #fff; } .bar { display: none; } .wrap { padding: 0; gap: 0; }
  .sheet { box-shadow: none; border: none; page-break-after: always; } }
"""

PAGE = """<!DOCTYPE html><html lang="ru"><head><meta charset="utf-8">
<title>__TITLE__</title><style>__STYLE__</style></head><body>
<div class="bar"><b>__TITLE__</b><span>листов: __COUNT__</span>
<button onclick="window.print()">Печать</button></div>
<div class="wrap">__SHEETS__</div></body></html>"""

# Для PDF: только то, что поддерживает сборщик pymupdf (без flex и absolute)
PRINT_STYLE = """
@page { size: A4; margin: 16mm 14mm 14mm 14mm; }
body { font-family: "Times New Roman", serif; font-size: 11.5pt; color: #000; }
.appendix { text-align: right; font-weight: bold; font-size: 11.5pt; }
.note-mark { text-align: right; font-style: italic; font-size: 9pt; }
h2 { text-align: center; font-size: 13pt; text-transform: uppercase; margin: 10pt 0 8pt; }
table.form { width: 100%; border-collapse: collapse; font-size: 10pt; margin-bottom: 8pt; }
table.form th, table.form td { border: 0.6pt solid #000; padding: 2pt 3pt; vertical-align: top; }
table.form thead th { background-color: #eeeeee; font-weight: bold; text-align: center; }
p.text { font-size: 10.5pt; margin: 0 0 3pt; text-align: justify; }
p.blank-note { font-size: 8pt; font-style: italic; color: #444444; }
p.note { font-size: 10pt; margin: 2pt 0; }
"""


PAGE_ONE = """<!DOCTYPE html><html lang="ru"><head><meta charset="utf-8">
<title>__TITLE__</title><style>__STYLE__</style></head><body>
<div class="wrap">__SHEETS__</div></body></html>"""


def one_page(entry, number):
    """HTML одного листа для экрана (с рамкой A4), без панели кнопок и без «Печать»."""
    appendix_2 = find_appendix(entry, number)
    if appendix_2 is None:
        return ""
    return (PAGE_ONE.replace("__TITLE__", "%s — приложение № %s"
                             % (_escape(entry.get("short", "")), _escape(number)))
                    .replace("__STYLE__", STYLE)
                    .replace("__SHEETS__", blank_page(entry, appendix_2)))


def blanks_page(entry, limit=20):
    """HTML со всеми приложениями закона (для экрана)."""
    appendices = parse_appendices(entry)[:limit]
    sheets = [blank_page(entry, item) for item in appendices]
    if not sheets:
        sheets = ['<div class="sheet"><p class="text">В комплекте этого документа '
                 'приложений нет — таблицы идут внутри текста.</p></div>']
    return (PAGE.replace("__TITLE__", "%s — бланки и таблицы приложений"
                         % _escape(entry.get("short", "")))
                .replace("__STYLE__", STYLE)
                .replace("__COUNT__", str(len(appendices)))
                .replace("__SHEETS__", "".join(sheets)))


# ------------------------------------------------------------------------------ скачивание
def file_name(entry, number, extension="pdf"):
    """Имя файла без мусора: «Правила 170 — приложение 3 — ЖУРНАЛ ....pdf»."""
    appendix_2 = find_appendix(entry, number)
    title_name = "приложение %s" % number
    if appendix_2:
        lines_2 = [line_2 for line_2 in appendix_2["heading"][1:]
                  if line_2 and not line_2.startswith("(")]
        if lines_2:
            title_name += " — " + lines_2[0]
    base_html = "%s, %s" % (entry.get("short", "документ"), title_name)
    safe = re.sub(r"[\\/:*?\"<>|\n\r\t]+", " ", base_html)
    safe = re.sub(r"\+", " плюс ", safe)
    safe = re.sub(r"\s+", " ", safe).strip(" .")
    return "%s.%s" % (safe[:120], extension)


def _sheet_body(entry, appendix):
    """Тело листа без внешней рамки — для PDF и для чистого HTML."""
    title = [line_2 for line_2 in appendix["heading"]
                 if not line_2.lower().startswith("приложение")]
    mark = ""
    if title and title[0].startswith("("):
        mark = '<div class="note-mark">%s</div>' % _escape(title.pop(0))
    title_name = "<br>".join(_escape(line_2) for line_2 in title[:4])
    content = []
    for kind, part in appendix["blocks"]:
        content.append(_table_html(part, "журнал") if kind == "table"
                          else _text_html(part))
    return ('<div class="appendix">Приложение № %s</div>%s<h2>%s</h2>%s'
            % (_escape(appendix["number"]), mark, title_name, "".join(content)))


def single_html(entry, number):
    """Чистый HTML одного бланка: без панелей, без служебных фраз — только документ."""
    appendix_2 = find_appendix(entry, number)
    if appendix_2 is None:
        return ""
    return ('<!DOCTYPE html><html lang="ru"><head><meta charset="utf-8">'
            '<title>%s</title><style>%s</style></head><body>%s</body></html>'
            % (_escape(file_name(entry, number, "html")), PRINT_STYLE,
               _sheet_body(entry, appendix_2)))


def single_pdf(entry, number):
    """PDF одного бланка (сборка pymupdf). Возвращает байты или None, если не вышло."""
    appendix_2 = find_appendix(entry, number)
    if appendix_2 is None:
        return None
    try:
        import pymupdf                        # noqa: PLC0415
    except Exception:      # noqa: BLE001
        return None
    markup = ('<html><head><meta charset="utf-8"><style>%s</style></head><body>%s'
                '</body></html>' % (PRINT_STYLE, _sheet_body(entry, appendix_2)))
    try:
        history = pymupdf.Story(html=markup)
        buffer = pymupdf.io.BytesIO()
        writer = pymupdf.DocumentWriter(buffer)
        sheet = pymupdf.paper_rect("a4")
        place_2 = sheet + (20, 20, -20, -20)
        more = 1
        while more:
            device = writer.begin_page(sheet)
            more, _ = history.place(place_2)
            history.draw(device)
            writer.end_page()
        writer.close()
        return buffer.getvalue()
    except Exception:      # noqa: BLE001 — сборка PDF не удалась: отдадим только HTML
        return None


def all_html(entry):
    """Все приложения одним чистым HTML — для скачивания «всё сразу»."""
    appendices = parse_appendices(entry)
    if not appendices:
        return ""
    parts = ['<div style="page-break-after: always;">%s</div>'
             % _sheet_body(entry, appendix_2) for appendix_2 in appendices]
    return ('<!DOCTYPE html><html lang="ru"><head><meta charset="utf-8">'
            '<title>%s — приложения</title><style>%s</style></head><body>%s</body></html>'
            % (_escape(entry.get("short", "")), PRINT_STYLE, "".join(parts)))


def appendices_count(entry):
    """Сколько приложений и сколько из них с таблицами."""
    appendices = parse_appendices(entry)
    return {"appendix_count": len(appendices),
            "with_tables": len([item for item in appendices if item["tables"]])}


if __name__ == "__main__":
    import sys                               # noqa: PLC0415

    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    import laws                              # noqa: PLC0415

    for entry in laws.CATALOG:
        appendices = parse_appendices(entry)
        print("%-52s приложений %2d | с таблицами %2d"
              % (entry["label"][:52], len(appendices),
                 len([item for item in appendices if item["tables"]])))
        for appendix_2 in appendices:
            text_of = sum(len(part) for kind, part in appendix_2["blocks"] if kind == "text")
            print("   N %-5s стр.%-5d таблиц %d, строк текста %-3d | %s"
                  % (appendix_2["number"], appendix_2["line"], len(appendix_2["tables"]),
                     text_of, " ".join(appendix_2["heading"][1:3])[:44]))


