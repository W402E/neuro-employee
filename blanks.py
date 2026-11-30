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

НАЧАЛО_ПРИЛОЖЕНИЯ = re.compile(
    r'(?i)^\s*"?\s*приложение\s*(?:N|№)\s*(\d+(?:\(?\d\)?)?)(?:\s+(\d)\b)?')
ТАБЛИЦА, КОНЕЦ_ТАБЛИЦЫ = "[таблица]", "[конец таблицы]"
ПРИМЕЧАНИЕ = re.compile(r"(?i)^\s*(примечани|сведения заполняются)")
# В PDF заголовок идёт капсом и может стоять не с начала строки
НАЧАЛО_ПРИЛОЖЕНИЯ_PDF = re.compile(r"(?i)ПРИЛОЖЕНИЕ\s*(?:N|№)\s*(\d+(?:\.\d+)?)")
# Следы сайтов-источников в PDF (реклама правовых баз) — в бланк не попадают
КОНТЕКСТ_МУСОР = re.compile(r"(?i)(надежн\w+ правов\w+ поддержк|консультантплюс|consultant\.ru|"
                            r"документ предоставлен|гарант\.ру|garant\.ru|www\.\w+\.ru)")
ПУСТЫХ_СТРОК = 8            # сколько пустых строк дорисовать бланку без данных
ПРЕДЕЛ_ТЕКСТА = 160         # сколько строк обычного текста брать из приложения


# ------------------------------------------------------------------------------ разбор приложения
def _escape(text):
    return html.escape(str(text or ""))


def read_lines(entry):
    """Строки текста закона (для pdf-сканов приложений нет — там нет текстового слоя)."""
    путь = os.path.join(LAWS_DIR, entry["file"])
    if not os.path.exists(путь):
        return []
    with open(путь, encoding="utf-8", errors="replace") as handle:
        return handle.read().splitlines()


def _cells(line):
    return [cell.strip() for cell in line.split("|")]


def _is_blank_row(cells):
    return all(not cell for cell in cells)


def _appendix_number(match):
    """«Приложение № 1 1» в тексте — это приложение № 1(1); «№ 3» — просто 3."""
    номер, добавка = match.group(1), match.group(2)
    if добавка and not any(sign in номер for sign in "()"):
        return "%s(%s)" % (номер, добавка)
    return номер


def _join_continuation(rows):
    """Склеить строки-продолжения: пустая первая клетка → дописать в предыдущую строку."""
    склеенные = []
    for cells in rows:
        if not cells or _is_blank_row(cells):
            continue
        if склеенные and not cells[0]:
            прежние = склеенные[-1]
            for index, cell in enumerate(cells):
                if not cell:
                    continue
                while len(прежние) <= index:
                    прежние.append("")
                прежние[index] = (прежние[index] + " " + cell).strip()
            continue
        склеенные.append(list(cells))
    return склеенные


def _split_header(rows):
    """Отделить шапку от данных.

    * шапка — первая строка;
    * если вторая строка «дырявая» (есть пустые клетки) или шире первой — это нижняя
      строка шапки с подколонками (как «Отметка об исполнении» → «дата», «расписка»);
    * строка вида «1|2|3|4» — не шапка, а нумерация колонок: остаётся в данных.
    """
    if not rows:
        return [], []
    верх = rows[0]
    if len(rows) > 1:
        низ = rows[1]
        непустые = [cell for cell in низ if cell]
        только_цифры = bool(непустые) and all(re.fullmatch(r"\d{1,3}", cell)
                                              for cell in непустые)
        if not только_цифры and (any(not cell for cell in низ) or len(низ) > len(верх)):
            return [верх, низ], rows[2:]
    return [верх], rows[1:]


def parse_appendices(entry):
    """Все приложения документа: из текста, а если там их нет — из PDF-скана."""
    приложения = parse_appendices_text(entry)
    if приложения:
        return приложения
    return parse_appendices_pdf(entry)


def parse_appendices_pdf(entry):
    """Приложения из PDF-скана: страница с «ПРИЛОЖЕНИЕ № N» начинает приложение.

    Таблицы берём встроенным распознаванием pymupdf (find_tables) — так клетки остаются
    клетками, а не строкой текста. Если распознавания нет, страница идёт текстом.
    """
    имя = entry.get("scan") or (entry.get("file") if str(entry.get("file", "")).endswith(".pdf")
                                else "")
    if not имя:
        return []
    путь = os.path.join(LAWS_DIR, имя)
    if not os.path.exists(путь):
        return []
    try:
        import pymupdf                        # noqa: PLC0415
    except Exception:      # noqa: BLE001
        return []
    документ = pymupdf.open(путь)
    страницы = []
    for номер, страница in enumerate(документ, 1):
        текст = страница.get_text() or ""
        заголовки = НАЧАЛО_ПРИЛОЖЕНИЯ_PDF.findall(текст)
        таблицы = []
        try:
            for таблица in страница.find_tables().tables:
                данные = [[(клетка or "").strip() for клетка in строка]
                          for строка in таблица.extract()]
                if any(any(клетка for клетка in строка) for строка in данные):
                    таблицы.append(данные)
        except Exception:      # noqa: BLE001 — распознавание таблиц не удалось: страница текстом
            таблицы = []
        страницы.append({"page": номер, "text": текст, "heads": заголовки, "tables": таблицы})
    документ.close()

    приложения, текущее, встреченные = [], None, {}
    for страница in страницы:
        номер_приложения = страница["heads"][0] if страница["heads"] else None
        if номер_приложения and (текущее is None or текущее["number"] != номер_приложения):
            # в одном приказе бывает два приложения с одним номером (к Правилам и к Порядку):
            # второй получает в номер страницу, чтобы выбор в списке не путался
            номер = номер_приложения
            встреченные[номер_приложения] = встреченные.get(номер_приложения, 0) + 1
            if встреченные[номер_приложения] > 1:
                номер = "%s (стр. %d)" % (номер_приложения, страница["page"])
            заголовок = ["Приложение № %s" % номер]
            # название берём из строк ПОСЛЕ заголовка, а не с начала страницы
            найдено = НАЧАЛО_ПРИЛОЖЕНИЯ_PDF.search(страница["text"])
            начало = страница["text"].find(найдено.group(0)) if найдено else 0
            строки_после = [строка.strip() for строка in страница["text"][начало:].splitlines()
                            if строка.strip()][1:]
            мусор = re.compile(r"(?i)(зарегистрирован|министерств\w* юстиции|^\d+$|^-+$|<1>|"
                               r"^приложение\s*(?:N|№)|надежн\w+ правов\w+ поддержк|"
                               r"консультантплюс|consultant|^от\s+\d{1,2}\s+\w+\s+\d{4}\s*г\.\s*N|"
                               r"^страница\s+\d+\s+из\s+\d+|^приказ\s+\w+\s+росси\w*\s+от\s+[\d.]+|"
                               r"^к\s+(?:приказу|порядку|правилам|постановлению))")
            НАЗВАНИЕ_СЛОВА = re.compile(r"(?i)(ФОРМА|ПОРЯДОК|ПРАВИЛА|ПЕРЕЧЕНЬ|ЖУРНАЛ|ПАСПОРТ|"
                                        r"АКТ|ГРАФИК|СХЕМА|ТРЕБОВАНИЯ|ПЕРИОДИЧНОСТЬ|НОРМАТИВ|"
                                        r"РАСЧЕТ|УСЛОВИЯ|СПИСОК|ОПИСЬ|ЗАКЛЮЧЕНИЕ|ПРОТОКОЛ)")
            начали = False
            for строка in строки_после:
                if мусор.search(строка):
                    continue
                букв = [знак for знак in строка if знак.isalpha()]
                заглавных = [знак for знак in букв if знак.isupper()]
                громкая = bool(букв) and len(заглавных) / len(букв) > 0.7
                if not начали and not (НАЗВАНИЕ_СЛОВА.search(строка) or громкая):
                    continue
                начали = True
                заголовок.append(строка)
                if len(заголовок) >= 5:
                    break
            текущее = {"number": номер, "line": страница["page"],
                       "heading": заголовок, "blocks": [], "tables": [], "notes": [],
                       "source": "pdf", "pages": [страница["page"]]}
            приложения.append(текущее)
        if текущее is None:
            continue
        текущее["pages"].append(страница["page"])
        for таблица in страница["tables"]:
            текущее["tables"].append(таблица)
            текущее["blocks"].append(("table", таблица))
        остаток = [строка.strip() for строка in страница["text"].splitlines() if строка.strip()]
        # следы сайта-источника в PDF (Консультант и подобные) в бланк не берём
        остаток = [строка for строка in остаток if not КОНТЕКСТ_МУСОР.search(строка)]
        взято = sum(len(часть) for вид, часть in текущее["blocks"] if вид == "text")
        if остаток and not страница["tables"] and взято < ПРЕДЕЛ_ТЕКСТА:
            текущее["blocks"].append(("text", остаток[:max(1, ПРЕДЕЛ_ТЕКСТА - взято)]))
    return приложения


def parse_appendices_text(entry):
    """Все приложения закона.

    Возвращает список словарей:
        number, line, heading (строки заголовка), blocks (таблицы и текст по порядку),
        tables (только таблицы), notes (примечания).
    """
    строки = read_lines(entry)
    приложения = []
    номер_строки = 0
    while номер_строки < len(строки):
        совпало = НАЧАЛО_ПРИЛОЖЕНИЯ.match(строки[номер_строки])
        if not совпало:
            номер_строки += 1
            continue
        начало, номер = номер_строки, _appendix_number(совпало)
        заголовок = [строки[номер_строки].strip()]
        номер_строки += 1
        while (номер_строки < len(строки) and строки[номер_строки].strip() != ТАБЛИЦА
               and not НАЧАЛО_ПРИЛОЖЕНИЯ.match(строки[номер_строки])
               and len(заголовок) < 10):
            строка = строки[номер_строки].strip()
            if строка:
                заголовок.append(строка)
            номер_строки += 1
        таблицы, блоки, буфер = [], [], []
        взято_текста = 0
        while номер_строки < len(строки) and not НАЧАЛО_ПРИЛОЖЕНИЯ.match(строки[номер_строки]):
            строка = строки[номер_строки]
            if строка.strip() == ТАБЛИЦА:
                if буфер:
                    блоки.append(("text", list(буфер)))
                    буфер.clear()
                номер_строки += 1
                rows = []
                while (номер_строки < len(строки)
                       and строки[номер_строки].strip() != КОНЕЦ_ТАБЛИЦЫ
                       and not НАЧАЛО_ПРИЛОЖЕНИЯ.match(строки[номер_строки])):
                    if строки[номер_строки].strip():
                        rows.append(_cells(строки[номер_строки]))
                    else:
                        break
                    номер_строки += 1
                if номер_строки < len(строки) and строки[номер_строки].strip() == КОНЕЦ_ТАБЛИЦЫ:
                    номер_строки += 1
                if rows:
                    таблицы.append(rows)
                    блоки.append(("table", rows))
                continue
            строка = строка.strip()
            if строка:
                if взято_текста < ПРЕДЕЛ_ТЕКСТА:
                    буфер.append(строка)
                    взято_текста += 1
            elif буфер:
                блоки.append(("text", list(буфер)))
                буфер.clear()
            номер_строки += 1
        if буфер:
            блоки.append(("text", list(буфер)))
        примечания = [строка for вид, часть in блоки if вид == "text" for строка in часть
                      if ПРИМЕЧАНИЕ.match(строка)][:6]
        приложения.append({"number": номер, "line": начало + 1, "heading": заголовок,
                           "blocks": блоки, "tables": таблицы, "notes": примечания})
    return приложения


def appendix_list(entry):
    """Короткий список приложений для выбора: номер, заголовок, есть ли таблица."""
    список = []
    for приложение in parse_appendices(entry):
        заголовок = [строка for строка in приложение["heading"][1:]
                     if not строка.lower().startswith("приложение")]
        # «к приказу …» — это не название, а ссылка на документ: показываем её в конце
        ссылки = [строка for строка in заголовок
                  if строка.lower().startswith(("к приказу", "к порядку", "к правилам"))]
        прочие = [строка for строка in заголовок if строка not in ссылки]
        заголовок = прочие + ссылки
        название = " ".join(заголовок[:3]).strip() or "без названия"
        название = re.sub(r"\s+", " ", название)
        список.append({"number": приложение["number"], "title": название[:110],
                       "has_table": bool(приложение["tables"]),
                       "tables": len(приложение["tables"])})
    return список


def find_appendix(entry, number):
    """Приложение по номеру («3», «1(1)»)."""
    for приложение in parse_appendices(entry):
        if приложение["number"] == str(number).strip():
            return приложение
    return None


# ------------------------------------------------------------------------------ лист A4
def _header_html(rows):
    """Шапка: одна строка — как есть; две — верхняя «растёт» вправо, нижняя даёт подколонки."""
    if not rows:
        return ""
    ширина = max(len(row) for row in rows)
    if len(rows) == 1:
        cells = rows[0]
        html_cells = "".join("<th>%s</th>" % _escape(cell) for cell in cells)
        if len(cells) < ширина:
            html_cells += "<th></th>" * (ширина - len(cells))
        return "<thead><tr>%s</tr></thead>" % html_cells

    верх, низ = rows[0], rows[-1]
    ширина = max(len(верх), len(низ))
    куски = []
    for index, cell in enumerate(верх):
        лишние = ширина - len(верх)
        if index == len(верх) - 1 and лишние > 0:
            куски.append('<th colspan="%d" rowspan="2">%s</th>'
                         % (лишние + 1, _escape(cell)))
        else:
            куски.append('<th rowspan="2">%s</th>' % _escape(cell))
    верх_html = "".join(куски)
    непустые = [cell for cell in низ if cell]
    if непустые and len(низ) > len(непустые):
        низ = низ[len(низ) - len(непустые):]
    низ_html = "".join("<th>%s</th>" % _escape(cell) for cell in низ)
    return "<thead><tr>%s</tr><tr>%s</tr></thead>" % (верх_html, низ_html)


def _body_html(rows, width):
    куски = []
    for cells in rows:
        html_cells = "".join("<td>%s</td>" % _escape(cell) for cell in cells)
        if len(cells) < width:
            html_cells += "<td></td>" * (width - len(cells))
        куски.append("<tr>%s</tr>" % html_cells)
    return "<tbody>%s</tbody>" % "".join(куски)


def _table_html(rows, blank_marker="форма"):
    ширина = max((len(row) for row in rows), default=0) or 1
    шапка, данные = _split_header(rows)
    данные = _join_continuation(данные)
    head = _header_html(шапка)
    if данные:
        body, подпись = _body_html(данные, ширина), ""
    else:
        body = "<tbody>%s</tbody>" % "".join(
            "<tr>%s</tr>" % ("<td>&nbsp;</td>" * ширина) for _ in range(ПУСТЫХ_СТРОК))
        подпись = ('<p class="blank-note">бланк: %s — строки пустые для заполнения</p>'
                   % _escape(blank_marker))
    return '<table class="form">%s%s</table>%s' % (head, body, подпись)


def _text_html(lines, css_class="text"):
    return "".join('<p class="%s">%s</p>' % (css_class, _escape(строка)) for строка in lines)


def blank_page(entry, appendix):
    """Один лист A4: номер приложения, заголовок, таблицы и текст, примечания."""
    заголовок = [строка for строка in appendix["heading"]
                 if not строка.lower().startswith(("приложение", "приложение"))]
    пометка = ""
    if заголовок and заголовок[0].startswith("("):
        пометка = '<div class="note-mark">%s</div>' % _escape(заголовок.pop(0))
    название = "<br>".join(_escape(строка) for строка in заголовок[:4])
    содержимое = []
    for вид, часть in appendix["blocks"]:
        if вид == "table":
            содержимое.append(_table_html(часть, "журнал"))
        else:
            содержимое.append(_text_html(часть))
    return ('<div class="sheet">'
            '<div class="sheet-head"><div class="appendix">Приложение № %s</div>%s</div>'
            '<h2>%s</h2>%s'
            '<div class="sheet-foot"><span>%s</span><span>приложение № %s</span></div>'
            '</div>'
            % (_escape(appendix["number"]), пометка, название, "".join(содержимое),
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
    приложение = find_appendix(entry, number)
    if приложение is None:
        return ""
    return (PAGE_ONE.replace("__TITLE__", "%s — приложение № %s"
                             % (_escape(entry.get("short", "")), _escape(number)))
                    .replace("__STYLE__", STYLE)
                    .replace("__SHEETS__", blank_page(entry, приложение)))


def blanks_page(entry, limit=20):
    """HTML со всеми приложениями закона (для экрана)."""
    приложения = parse_appendices(entry)[:limit]
    листы = [blank_page(entry, item) for item in приложения]
    if not листы:
        листы = ['<div class="sheet"><p class="text">В комплекте этого документа '
                 'приложений нет — таблицы идут внутри текста.</p></div>']
    return (PAGE.replace("__TITLE__", "%s — бланки и таблицы приложений"
                         % _escape(entry.get("short", "")))
                .replace("__STYLE__", STYLE)
                .replace("__COUNT__", str(len(приложения)))
                .replace("__SHEETS__", "".join(листы)))


# ------------------------------------------------------------------------------ скачивание
def file_name(entry, number, extension="pdf"):
    """Имя файла без мусора: «Правила 170 — приложение 3 — ЖУРНАЛ ....pdf»."""
    приложение = find_appendix(entry, number)
    название = "приложение %s" % number
    if приложение:
        строки = [строка for строка in приложение["heading"][1:]
                  if строка and not строка.startswith("(")]
        if строки:
            название += " — " + строки[0]
    основа = "%s, %s" % (entry.get("short", "документ"), название)
    безопасно = re.sub(r"[\\/:*?\"<>|\n\r\t]+", " ", основа)
    безопасно = re.sub(r"\+", " плюс ", безопасно)
    безопасно = re.sub(r"\s+", " ", безопасно).strip(" .")
    return "%s.%s" % (безопасно[:120], extension)


def _sheet_body(entry, appendix):
    """Тело листа без внешней рамки — для PDF и для чистого HTML."""
    заголовок = [строка for строка in appendix["heading"]
                 if not строка.lower().startswith("приложение")]
    пометка = ""
    if заголовок and заголовок[0].startswith("("):
        пометка = '<div class="note-mark">%s</div>' % _escape(заголовок.pop(0))
    название = "<br>".join(_escape(строка) for строка in заголовок[:4])
    содержимое = []
    for вид, часть in appendix["blocks"]:
        содержимое.append(_table_html(часть, "журнал") if вид == "table"
                          else _text_html(часть))
    return ('<div class="appendix">Приложение № %s</div>%s<h2>%s</h2>%s'
            % (_escape(appendix["number"]), пометка, название, "".join(содержимое)))


def single_html(entry, number):
    """Чистый HTML одного бланка: без панелей, без служебных фраз — только документ."""
    приложение = find_appendix(entry, number)
    if приложение is None:
        return ""
    return ('<!DOCTYPE html><html lang="ru"><head><meta charset="utf-8">'
            '<title>%s</title><style>%s</style></head><body>%s</body></html>'
            % (_escape(file_name(entry, number, "html")), PRINT_STYLE,
               _sheet_body(entry, приложение)))


def single_pdf(entry, number):
    """PDF одного бланка (сборка pymupdf). Возвращает байты или None, если не вышло."""
    приложение = find_appendix(entry, number)
    if приложение is None:
        return None
    try:
        import pymupdf                        # noqa: PLC0415
    except Exception:      # noqa: BLE001
        return None
    разметка = ('<html><head><meta charset="utf-8"><style>%s</style></head><body>%s'
                '</body></html>' % (PRINT_STYLE, _sheet_body(entry, приложение)))
    try:
        история = pymupdf.Story(html=разметка)
        буфер = pymupdf.io.BytesIO()
        писатель = pymupdf.DocumentWriter(буфер)
        лист = pymupdf.paper_rect("a4")
        место = лист + (20, 20, -20, -20)
        ещё = 1
        while ещё:
            устройство = писатель.begin_page(лист)
            ещё, _ = история.place(место)
            история.draw(устройство)
            писатель.end_page()
        писатель.close()
        return буфер.getvalue()
    except Exception:      # noqa: BLE001 — сборка PDF не удалась: отдадим только HTML
        return None


def all_html(entry):
    """Все приложения одним чистым HTML — для скачивания «всё сразу»."""
    приложения = parse_appendices(entry)
    if not приложения:
        return ""
    части = ['<div style="page-break-after: always;">%s</div>'
             % _sheet_body(entry, приложение) for приложение in приложения]
    return ('<!DOCTYPE html><html lang="ru"><head><meta charset="utf-8">'
            '<title>%s — приложения</title><style>%s</style></head><body>%s</body></html>'
            % (_escape(entry.get("short", "")), PRINT_STYLE, "".join(части)))


def appendices_count(entry):
    """Сколько приложений и сколько из них с таблицами."""
    приложения = parse_appendices(entry)
    return {"appendix_count": len(приложения),
            "with_tables": len([item for item in приложения if item["tables"]])}


if __name__ == "__main__":
    import sys                               # noqa: PLC0415

    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    import laws                              # noqa: PLC0415

    for entry in laws.CATALOG:
        приложения = parse_appendices(entry)
        print("%-52s приложений %2d | с таблицами %2d"
              % (entry["label"][:52], len(приложения),
                 len([item for item in приложения if item["tables"]])))
        for приложение in приложения:
            текста = sum(len(часть) for вид, часть in приложение["blocks"] if вид == "text")
            print("   N %-5s стр.%-5d таблиц %d, строк текста %-3d | %s"
                  % (приложение["number"], приложение["line"], len(приложение["tables"]),
                     текста, " ".join(приложение["heading"][1:3])[:44]))


