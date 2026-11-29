# -*- coding: utf-8 -*-
r"""READER — читалка закона в одну страницу: оглавление, текст, сведения (25.11.2026).

Зачем отдельный модуль: приложение на Streamlit показывает содержимое блоками, и это удобно,
но для чтения документа нужен один экран с тремя колонками, как в справочных системах:
  * слева — оглавление с переходами;
  * в центре — текст с таблицами, формами и подсветкой найденного;
  * справа — реквизиты, статус и печатные формы.

Страница собирается целиком в Python и открывается в рамке: все элементы — одна сетка,
поэтому колонки, полоса поиска и свёртывание работают без перезагрузки и без запросов.

Правило: имена латиницей, русский текст только на экране; текст рисует браузер,
поэтому кириллица видна на любой машине.
"""
import html as html_module
import re

import blanks
import laws


def _escape(text):
    return html_module.escape(str(text))


def _table_html(rows, wrap):
    """Строки «ячейка|ячейка» → настоящая таблица; первая строка и подзаголовки — в шапку."""
    if not rows:
        return ""
    head_rows, body_rows = [], []
    for number, cells in enumerate(rows):
        if number == 0 or (cells and not cells[0].strip()):
            head_rows.append(cells)
        else:
            body_rows.append(cells)

    def row(cells, tag):
        return "<tr>%s</tr>" % "".join("<%s>%s</%s>" % (tag, wrap(cell), tag) for cell in cells)

    return ('<table class="law"><thead>%s</thead><tbody>%s</tbody></table>'
            % ("".join(row(cells, "th") for cells in head_rows),
               "".join(row(cells, "td") for cells in body_rows)))


def body_html(lines, phrase=""):
    """Тело документа: абзацы, таблицы, формы, подсветка совпадений."""
    pattern = re.compile(re.escape(phrase), re.IGNORECASE) if (phrase or "").strip() else None

    def wrap(text):
        escaped = _escape(text)
        if pattern is None:
            return escaped
        return pattern.sub(lambda match: "<mark>%s</mark>" % match.group(0), escaped)

    pieces, table_rows, form_rows = [], [], []
    mode = ""

    def flush_form():
        if form_rows:
            pieces.append('<pre class="form">%s</pre>' % _escape("\n".join(form_rows)))
            form_rows.clear()

    for number, line in enumerate(lines, 1):
        stripped = line.strip()
        if stripped == "[таблица]":
            mode, table_rows = "table", []
            continue
        if stripped == "[конец таблицы]":
            pieces.append(_table_html(table_rows, wrap))
            mode, table_rows = "", []
            continue
        if stripped == "[форма]":
            mode, form_rows = "form", []
            continue
        if stripped == "[конец формы]":
            flush_form()
            mode = ""
            continue
        if mode == "table":
            table_rows.append([cell.strip() for cell in stripped.split("|")])
            continue
        if mode == "form":
            form_rows.append(stripped)
            continue
        if line.count("|") >= 2:
            pieces.append('<pre class="form">%s</pre>' % _escape(line))
            continue
        if stripped:
            pieces.append('<p id="line-%d">%s</p>' % (number, wrap(line)))
        else:
            pieces.append('<p id="line-%d">&nbsp;</p>' % number)
    if mode == "table" and table_rows:
        pieces.append(_table_html(table_rows, wrap))
    flush_form()
    return "\n".join(pieces)


def sidebar_html(items):
    """Левая колонка: оглавление с переходами на строку или лист."""
    if not items:
        return '<div class="empty">Оглавление не распозналось — листайте текст.</div>'
    pieces = ['<ul class="toc">']
    for piece in items:
        title = _escape(piece["title"][:120])
        if piece["is_page"]:
            pieces.append('<li><a href="#" data-page="%d">%s</a></li>'
                          % (piece["position"], title))
        else:
            pieces.append('<li><a href="#line-%d">%s</a></li>' % (piece["position"], title))
    pieces.append("</ul>")
    return "\n".join(pieces)


def panel_html(model, entry):
    """Правая колонка: реквизиты, бланки приложений, где закон требует документ."""
    rows = []
    for name, value in model["rows"]:
        if name in ("Объём в комплекте", "Файл в комплекте"):
            continue
        rows.append('<div class="row"><div class="key">%s</div><div class="val">%s</div></div>'
                    % (_escape(name), _escape(value)))
    # Печатные формы и таблицы приложений показываются листами A4 ниже на странице.
    # Внешних ссылок нет совсем: ни чужих сайтов, ни рекламы.
    статистика = {"appendix_count": 0, "with_tables": 0}
    try:
        статистика = blanks.appendices_count(entry)
    except Exception:      # noqa: BLE001
        pass
    forms_block = (
        '<div class="block"><div class="block-title">Бланки и таблицы приложений</div>'
        '<div class="block-note">Приложений: %d, из них с таблицами: %d. '
        'Показаны ниже на странице листами A4 — с рамкой, шапкой и клетками, '
        'кнопка «Печать» вверху листа. Внешних ссылок и рекламы нет.</div></div>'
        % (статистика.get("appendix_count", 0), статистика.get("with_tables", 0)))
    # Что сам закон требует оформить документом (акт, журнал, уведомление…) — из data/forms.json
    clauses_block = ""
    документные = laws.document_forms(entry["file"], limit=6)
    if документные:
        пункты = []
        for пункт in документные:
            пункты.append('<li><span class="key">%s</span> — %s</li>'
                          % (_escape(пункт["clause"]), _escape(пункт["form"])))
        clauses_block = (
            '<div class="block"><div class="block-title">Где закон требует документ '
            '(%d)</div><ul class="forms">%s</ul>'
            '<div class="block-note">Найдено правилом по словам «форма», «образец», '
            '«по форме». Адрес: пункт и строка.</div></div>'
            % (laws.document_forms_count(entry["file"]), "".join(пункты)))
    return ('<div class="block"><div class="block-title">Реквизиты документа</div>%s</div>%s%s'
            % ("".join(rows), forms_block, clauses_block))


PAGE = """<!DOCTYPE html><html lang="ru"><head><meta charset="utf-8">
<title>__LABEL__</title>
<style>
 * { box-sizing: border-box; }
 html, body { height: 100%; margin: 0; background: #eef1f5; color: #15233a;
   font-family: "Segoe UI", Arial, sans-serif; }
 .bar { position: sticky; top: 0; z-index: 30; display: flex; gap: 8px; align-items: center;
   padding: 8px 12px; background: #1f2b3a; color: #fff; }
 .bar button { padding: 6px 12px; border: 1px solid #6b7a8c; border-radius: 7px;
   background: #3b4552; color: #fff; font-size: 14px; font-weight: 600; cursor: pointer; }
 .bar button:hover { background: #48545f; }
 .bar input { flex: 1; min-width: 120px; padding: 7px 10px; border-radius: 7px;
   border: 1px solid #6b7a8c; font-size: 14px; }
 .bar .found { font-size: 13px; min-width: 130px; }
 .layout { display: grid; grid-template-columns: 280px minmax(0, 1fr) 330px; gap: 14px;
   padding: 14px; align-items: start; }
 .layout.lean { grid-template-columns: 0 minmax(0, 1fr) 0; }
 .layout.lean aside { display: none; }
 aside { background: #fff; border: 1px solid #cfd8e3; border-radius: 12px; padding: 10px 12px;
   position: sticky; top: 58px; max-height: calc(100vh - 80px); overflow: auto; }
 .toc { list-style: none; margin: 0; padding: 0; }
 .toc li { margin: 0 0 4px; }
 .toc a { display: block; padding: 5px 8px; border-radius: 7px; color: #1f5f9e;
   text-decoration: none; font-size: 13px; line-height: 1.3; }
 .toc a:hover, .toc a.active { background: #eaf1f9; }
 .doc { background: #fff; border: 1px solid #cfd8e3; border-radius: 12px; padding: 26px 34px;
   box-shadow: 0 4px 14px rgba(20,30,50,.07); }
 .doc h1 { font-family: "PT Serif", Georgia, serif; font-size: 22px; margin: 0 0 4px; }
 .doc .sub { color: #6b7785; font-size: 13px; margin-bottom: 18px; }
 .doc p { margin: 0 0 7px; text-align: justify; font-family: "PT Serif", Georgia, serif;
   font-size: __FONT__px; line-height: 1.5; white-space: pre-wrap; }
 .doc table.law { border-collapse: collapse; width: 100%; margin: 10px 0 14px; font-size: 13px; }
 .doc table.law th, .doc table.law td { border: 1px solid #9aa8b8; padding: 6px 8px;
   vertical-align: top; text-align: left; }
 .doc table.law th { background: #eef2f7; }
 .doc table.law tbody tr:nth-child(even) td { background: #fafbfd; }
 .doc pre.form { font-family: Consolas, "Courier New", monospace; font-size: 12px;
   white-space: pre-wrap; background: #f7f9fc; border-left: 3px solid #cfd8e3;
   padding: 10px 12px; margin: 8px 0 12px; }
 .doc mark { background: #ffe27a; border-radius: 3px; }
 .block { background: #fff; border: 1px solid #cfd8e3; border-radius: 12px; padding: 10px 12px;
   margin-bottom: 12px; }
 .block-title { font-weight: 700; font-size: 13px; margin-bottom: 8px; }
 .row { display: flex; gap: 8px; font-size: 12px; padding: 4px 0; border-bottom: 1px dashed #e6ebf1; }
 .row .key { flex: 0 0 118px; color: #6b7785; }
 .row .val { flex: 1; }
 .forms { margin: 0; padding-left: 16px; font-size: 12px; }
 .forms li { margin-bottom: 6px; }
 .forms .key { color: #6b7785; }
 .block-note { font-size: 11px; color: #6b7785; margin-top: 6px; line-height: 1.35; }
 .empty { font-size: 13px; color: #6b7785; }
 @media (max-width: 1200px) { .layout { grid-template-columns: 0 minmax(0, 1fr) 0; } aside { display: none; } }
</style></head><body>
<div class="bar">
  <button onclick="fontStep(-1)">−</button>
  <button onclick="fontStep(1)">+</button>
  <input id="q" placeholder="Поиск по документу (слово или фраза)"
         oninput="doSearch(this.value)" onkeydown="if(event.key==='Enter')nextHit(1)">
  <button onclick="nextHit(-1)">◀</button>
  <button onclick="nextHit(1)">▶</button>
  <span class="found" id="found">поиск по всему тексту</span>
  <button onclick="toggleLean()" id="lean">Свернуть колонки</button>
  <button onclick="scrollTo(0,0)">в начало</button>
</div>
<div class="layout" id="layout">
  <aside>__SIDEBAR__</aside>
  <div class="doc" id="doc">
    <h1>__LABEL__</h1>
    <div class="sub">официальный текст · файл __FILE__ · строк __LINES__</div>
    __BODY__
  </div>
  <aside>__PANEL__</aside>
</div>
<script>
const BASE_FONT = __FONT__;
let base = BASE_FONT;
const doc = document.getElementById('doc');
function fontStep(delta) {
  base = Math.min(28, Math.max(12, base + delta));
  doc.querySelectorAll('p').forEach(function (item) { item.style.fontSize = base + 'px'; });
}
let hits = [], current = -1;
function clearMarks() {
  doc.querySelectorAll('mark').forEach(function (mark) {
    mark.replaceWith(document.createTextNode(mark.textContent));
  });
  doc.normalize();
}
function doSearch(value) {
  clearMarks();
  hits = []; current = -1;
  const raw = (value || '').trim();
  const found = document.getElementById('found');
  if (raw.length < 2) { found.textContent = 'поиск по всему тексту'; return; }
  const needle = raw.toLowerCase();
  const walker = document.createTreeWalker(doc, NodeFilter.SHOW_TEXT);
  const nodes = [];
  while (walker.nextNode()) nodes.push(walker.currentNode);
  nodes.forEach(function (node) {
    const text = node.nodeValue;
    const low = text.toLowerCase();
    if (low.indexOf(needle) < 0) return;
    const fragment = document.createDocumentFragment();
    let last = 0, at = low.indexOf(needle);
    while (at >= 0) {
      fragment.appendChild(document.createTextNode(text.slice(last, at)));
      const mark = document.createElement('mark');
      mark.textContent = text.slice(at, at + needle.length);
      fragment.appendChild(mark);
      hits.push(mark);
      last = at + needle.length;
      at = low.indexOf(needle, last);
    }
    fragment.appendChild(document.createTextNode(text.slice(last)));
    node.replaceWith(fragment);
  });
  found.textContent = hits.length ? 'найдено ' + hits.length : 'не найдено';
  if (hits.length) nextHit(1);
}
function nextHit(step) {
  if (!hits.length) return;
  if (current >= 0) hits[current].style.outline = 'none';
  current = (current + step + hits.length) % hits.length;
  hits[current].style.outline = '2px solid #d0342c';
  hits[current].scrollIntoView({block: 'center'});
  document.getElementById('found').textContent =
    'найдено ' + hits.length + ' · место ' + (current + 1);
}
function toggleLean() {
  const layout = document.getElementById('layout');
  layout.classList.toggle('lean');
  document.getElementById('lean').textContent =
    layout.classList.contains('lean') ? 'Показать колонки' : 'Свернуть колонки';
}
document.querySelectorAll('.toc a').forEach(function (link) {
  link.addEventListener('click', function () {
    document.querySelectorAll('.toc a').forEach(function (other) { other.classList.remove('active'); });
    link.classList.add('active');
  });
});
</script></body></html>"""


def reader_page(entry, model, phrase="", font_size=16):
    """Готовая страница-читалка закона."""
    lines = laws.text_lines(entry)
    return (PAGE
            .replace("__LABEL__", _escape(entry["label"]))
            .replace("__FILE__", _escape(entry["file"]))
            .replace("__LINES__", str(len(lines)))
            .replace("__FONT__", str(max(10, min(30, int(font_size)))))
            .replace("__SIDEBAR__", sidebar_html(laws.contents(entry, 200)))
            .replace("__PANEL__", panel_html(model, entry))
            .replace("__BODY__", body_html(lines, phrase)))
