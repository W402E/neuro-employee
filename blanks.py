# -*- coding: utf-8 -*-
r"""BLANKS — таблицы приложений закона как чистые бланки на листе A4 (29.11.2026).

Слово пользователя: «таблицы, которые есть в приложении, должны выглядеть так же, как печатные
формы» — то есть лист с рамкой, шапкой и клетками, а не «своеобразная» таблица в тексте.

Откуда данные: только из текста закона (`data/laws/<файл>`). Ничего не выдумываем.
Где в законе бланк без данных (журнал, паспорт) — дорисовываем **пустые строки для заполнения**
и помечаем это словом «бланк», чтобы отличить от таблицы с данными.

Правила разбора:
  * приложение начинается строкой «Приложение N 3» или «ПРИЛОЖЕНИЕ № 1 к Правилам …»;
  * таблица — между «[таблица]» и «[конец таблицы]», ячейки разделены «|»;
  * строка с пувой первой клеткой — продолжение предыдущей (склеиваем по колонкам);
  * две шапки подряд — верхняя получает rowspan/colspan, нижняя даёт подколонки.
"""
import html
import os
import re

MODULE_DIR = os.path.dirname(os.path.abspath(__file__))
LAWS_DIR = os.path.join(MODULE_DIR, "data", "laws")

НАЧАЛО_ПРИЛОЖЕНИЯ = re.compile(
    r'(?i)^\s*"?\s*приложение\s*(?:N|№)\s*(\d+(?:\(?\d\)?)?)(?:\s+(\d)\b)?')


def _appendix_number(match):
    """«Приложение № 1 1» в тексте — это приложение № 1(1); «№ 3» — просто 3."""
    номер, добавка = match.group(1), match.group(2)
    if добавка and not any(sign in номер for sign in "()"):
        return "%s(%s)" % (номер, добавка)
    return номер
ТАБЛИЦА, КОНЕЦ_ТАБЛИЦЫ = "[таблица]", "[конец таблицы]"
ПРИМЕЧАНИЕ = re.compile(r"(?i)^\s*(примечани|примечания|сведения заполняются)")
ПУСТЫХ_СТРОК = 8            # сколько пустых строк дорисовать бланку без данных


def _escape(text):
    return html.escape(str(text or ""))


def read_lines(entry):
    """Строки текста закона (журнал из pdf не поддерживается — там скан)."""
    путь = os.path.join(LAWS_DIR, entry["file"])
    if not os.path.exists(путь):
        return []
    with open(путь, encoding="utf-8", errors="replace") as handle:
        return handle.read().splitlines()


def _cells(line):
    return [cell.strip() for cell in line.split("|")]


def _is_blank_row(cells):
    return all(not cell for cell in cells)


def _cell_text(cells, index):
    """Текст ячейки по номеру колонки; если такой нет — пусто."""
    return cells[index] if 0 <= index < len(cells) else ""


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
        только_цифры = [cell for cell in низ if cell] and all(
            re.fullmatch(r"\d{1,3}", cell) for cell in низ if cell)
        if not только_цифры and (any(not cell for cell in низ) or len(низ) > len(верх)):
            return [верх, низ], rows[2:]
    return [верх], rows[1:]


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
        elif index < len(верх) - 1:
            куски.append('<th rowspan="2">%s</th>' % _escape(cell))
        else:
            куски.append("<th rowspan=\"2\">%s</th>" % _escape(cell))
    верх_html = "".join(куски)
    # нижняя строка: ведущие пустые клетки уже накрыты верхней
    непустые = [cell for cell in низ if cell]
    if непустые and len(низ) > len(непустые):
        низ = низ[len(низ) - len(непустые):]
    низ_html = "".join("<th>%s</th>" % _escape(cell) for cell in низ)
    return ("<thead><tr>%s</tr><tr>%s</tr></thead>" % (верх_html, низ_html))


def _body_html(rows, width):
    куски = []
    for cells in rows:
        html_cells = "".join("<td>%s</td>" % _escape(cell) for cell in cells)
        if len(cells) < width:
            html_cells += "<td></td>" * (width - len(cells))
        куски.append("<tr>%s</tr>" % html_cells)
    return "<tbody>%s</tbody>" % "".join(куски)


def parse_appendices(entry):
    """Все приложения закона: номер, заголовок, строки таблицы, примечания, строка файла."""
    строки = read_lines(entry)
    приложения = []
    номер_строки = 0
    while номер_строки < len(строки):
        совпало = НАЧАЛО_ПРИЛОЖЕНИЯ.match(строки[номер_строки])
        if not совпало:
            номер_строки += 1
            continue
        начало = номер_строки
        номер = _appendix_number(совпало)
        заголовок = [строки[номер_строки].strip()]
        номер_строки += 1
        # текст до первой таблицы — заголовок приложения
        while (номер_строки < len(строки) and строки[номер_строки].strip() != ТАБЛИЦА
               and not НАЧАЛО_ПРИЛОЖЕНИЯ.match(строки[номер_строки])
               and len(заголовок) < 10):
            строка = строки[номер_строки].strip()
            if строка:
                заголовок.append(строка)
            номер_строки += 1
        таблицы, примечания = [], []
        видел_таблицу = False
        while номер_строки < len(строки) and not НАЧАЛО_ПРИЛОЖЕНИЯ.match(строки[номер_строки]):
            if строки[номер_строки].strip() == ТАБЛИЦА:
                видел_таблицу = True
                номер_строки += 1
                rows = []
                while (номер_строки < len(строки)
                       and строки[номер_строки].strip() != КОНЕЦ_ТАБЛИЦЫ
                       and not НАЧАЛО_ПРИЛОЖЕНИЯ.match(строки[номер_строки])):
                    строка = строки[номер_строки]
                    if строка.strip() and not ПРИМЕЧАНИЕ.match(строка):
                        rows.append(_cells(строка))
                    else:
                        break
                    номер_строки += 1
                if номер_строки < len(строки) and строки[номер_строки].strip() == КОНЕЦ_ТАБЛИЦЫ:
                    номер_строки += 1
                if rows:
                    таблицы.append(rows)
                continue
            строка = строки[номер_строки].strip()
            if строка:
                if ПРИМЕЧАНИЕ.match(строка) or видел_таблицу:
                    # после таблицы любой текст — пояснение, а не заголовок
                    if len(примечания) < 8:
                        примечания.append(строка)
                elif len(заголовок) < 14:
                    заголовок.append(строка)
            номер_строки += 1
        приложения.append({"number": номер, "line": начало + 1, "heading": заголовок,
                           "tables": таблицы, "notes": примечания})
    return приложения


def _table_html(rows, blank_marker):
    ширина = max((len(row) for row in rows), default=0) or 1
    шапка, данные = _split_header(rows)
    данные = _join_continuation(данные)
    head = _header_html(шапка)
    if данные:
        body = _body_html(данные, ширина)
        подпись = ""
    else:
        # данных нет — это бланк: дорисовываем пустые строки для заполнения
        body = "<tbody>%s</tbody>" % "".join(
            "<tr>%s</tr>" % ("<td>&nbsp;</td>" * ширина) for _ in range(ПУСТЫХ_СТРОК))
        подпись = '<div class="blank-note">бланк: %s — строки пустые для заполнения</div>' % (
            blank_marker)
    return '<table class="form">%s%s</table>%s' % (head, body, подпись)


def blank_page(entry, appendix):
    """Один лист A4: номер приложения, заголовок, таблицы, примечания."""
    заголовок = appendix["heading"]
    первый = заголовок[0] if заголовок else ""
    строки_заголовка = [строка for строка in заголовок[1:]
                        if not строка.lower().startswith("приложение")]
    шапка = '<div class="appendix">%s</div>' % _escape(первый)
    пометка = ""
    if строки_заголовка and строки_заголовка[0].startswith("("):
        пометка = '<div class="note-mark">%s</div>' % _escape(строки_заголовка.pop(0))
    название = "<br>".join(_escape(строка) for строка in строки_заголовка[:4])
    таблицы = "".join(_table_html(rows, "журнал" if appendix["number"] else "форма")
                      for rows in appendix["tables"]) or (
        '<div class="empty">В этом приложении нет таблицы — только текст.</div>')
    примечания = "".join('<p class="note">%s</p>' % _escape(строка)
                         for строка in appendix["notes"][:4])
    return ('<div class="sheet">'
            '<div class="sheet-head">%s%s</div>'
            '<h2>%s</h2>%s%s'
            '<div class="sheet-foot">лист «%s», приложение № %s</div>'
            '</div>'
            % (шапка, пометка, название, таблицы, примечания,
               _escape(entry.get("short", "")), _escape(appendix["number"])))


STYLE = """
* { box-sizing: border-box; }
body { margin: 0; background: #eceff3; font-family: "PT Serif", "Times New Roman", serif;
       color: #1c1f24; }
.wrap { padding: 18px; display: flex; flex-direction: column; gap: 18px; align-items: center; }
.sheet { width: 794px; min-height: 1123px; background: #fff; padding: 46px 52px 40px;
         border: 1px solid #c9d2dd; box-shadow: 0 6px 18px rgba(20,40,70,.12);
         position: relative; }
.sheet-head { display: flex; justify-content: space-between; font-size: 13px; }
.appendix { text-align: right; font-weight: 700; }
.note-mark { color: #57606a; font-style: italic; }
h2 { font-size: 15px; letter-spacing: .4px; text-align: center; text-transform: uppercase;
     margin: 14px 0 18px; line-height: 1.35; }
table.form { width: 100%; border-collapse: collapse; font-size: 11.5px; margin-bottom: 12px; }
table.form th, table.form td { border: 1px solid #2b3138; padding: 4px 5px; vertical-align: top;
     line-height: 1.3; }
table.form thead th { background: #eef2f7; font-weight: 700; text-align: center; }
table.form td:first-child { text-align: left; }
.blank-note { font-size: 10.5px; color: #57606a; font-style: italic; margin: -6px 0 12px; }
p.note { font-size: 10.5px; line-height: 1.35; margin: 4px 0; }
.empty { font-size: 12px; color: #57606a; font-style: italic; }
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


def blanks_page(entry, limit=20):
    """HTML со всеми бланками и таблицами приложений закона."""
    приложения = [item for item in parse_appendices(entry)][:limit]
    листы = [blank_page(entry, item) for item in приложения]
    if not листы:
        листы = ['<div class="sheet"><div class="empty">Приложений с таблицами в этом '
                 'документе не найдено.</div></div>']
    return (PAGE.replace("__TITLE__", "%s — бланки и таблицы приложений"
                         % _escape(entry.get("short", "")))
                .replace("__STYLE__", STYLE)
                .replace("__COUNT__", str(len(приложения)))
                .replace("__SHEETS__", "".join(листы)))


def appendices_count(entry):
    """Сколько приложений и сколько из них с таблицами."""
    приложения = parse_appendices(entry)
    с_таблицами = [item for item in приложения if item["tables"]]
    return {"appendix_count": len(приложения), "with_tables": len(с_таблицами)}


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
            print("   N %-4s стр.%-5d таблиц %d, строк %s | %s"
                  % (приложение["number"], приложение["line"], len(приложение["tables"]),
                     [len(rows) for rows in приложение["tables"]],
                     (приложение["heading"][-1] if приложение["heading"] else "")[:40]))

