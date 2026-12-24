# -*- coding: utf-8 -*-
r"""SITEMAP — карта сайта квадратиками: номер страницы, название, переход по щелчку (30.11.2026).

Слово пользователя: «нужна карта сайта наглядная, в виде квадратиков, видно номер страницы,
кликнув по квадратику — сразу попадаешь на нужную страницу».

Как это работает: каждая плитка — ссылка вида `?page=<ключ>`, открывается в целом окне
(`target="_top"`), потому что карта показывается внутри рамки. Приложение читает `?page=`
и показывает нужный раздел.

PAGES — единый список страниц. Он же используется приложением: один список, одно поведение.
"""
import html

VERSION = 5

# ключ, номер, название, короткое пояснение, кому (собственник / УК / общее)
PAGES = [
    ("home", 1, "Титульный лист", "документы, законы, учёт — один экран", "общее"),
    ("doc", 2, "Документ", "фото или файл → поля, проверка кодов, карточка", "общее"),
    ("laws", 3, "Законы", "9 документов: читалка, титул, бланки", "общее"),
    ("law", 4, "Закон целиком", "открывается из карточки закона", "общее"),
    ("blanks", 5, "Бланки приложений", "лист A4, скачать PDF или HTML", "общее"),
    ("owner", 6, "Собственник", "сколько придёт за месяц и сходится ли квитанция", "собственник"),
    ("calc", 7, "Расчёт за месяц", "формулы ПП 354, тарифы, доп. услуги", "собственник"),
    ("check", 8, "Сверка квитанции", "фото квитанции против расчёта", "собственник"),
    ("claim", 9, "Заявление", "вход в конструктор: акт, предписание, ответ", "собственник"),
    ("uk", 10, "Управляющая компания", "начисления, квитанции, обращения", "ук"),
    ("tariffs", 11, "Тарифы и нормативы", "только официальные источники со ссылками", "общее"),
    ("glossary", 12, "Сокращения", "библиотека сокращений и расшифровок", "общее"),
    ("about", 13, "О приложении", "как устроено, что умеет, границы", "общее"),
    ("map", 14, "Карта сайта", "эта страница", "общее"),
]

MARKS = {"собственник": "С", "ук": "УК", "общее": "•"}


def _escape(text):
    return html.escape(str(text or ""))


def find_page(key):
    """Страница по ключу: (ключ, номер, название, пояснение, кому)."""
    for record in PAGES:
        if record[0] == key:
            return record
    return None


def page_number(key):
    page = find_page(key)
    return page[1] if page else 0


# Дерево сайта: от главной вниз. Каждый узел — группа, каждый лист — страница.
TREE = [
    ("Титульный лист", "home", "точка входа: заголовок, разделы, карта справа", [
        ("Работа с документами", None, "", [
            ("Документ", "doc", "фото или файл → поля, коды, карточка"),
            ("Бланки приложений", "blanks", "лист A4 из приложения закона"),
        ]),
        ("Законы", None, "", [
            ("Все законы", "laws", "9 документов: читалка, титул, бланки"),
            ("Закон целиком", "law", "открывается из карточки"),
        ]),
        ("Собственник", "owner", "сколько придёт за месяц", [
            ("Расчёт за месяц", "calc", "формулы ПП 354 и тарифы"),
            ("Сверка квитанции", "check", "фото квитанции против расчёта"),
            ("Заявление", "claim", "конструктор документов"),
        ]),
        ("Управляющая компания", "uk", "начисления и обращения", []),
        ("Справочники", None, "", [
            ("Тарифы и нормативы", "tariffs", "официальные источники"),
            ("Сокращения", "glossary", "библиотека расшифровок"),
            ("О приложении", "about", "что умеет и чего не делает"),
        ]),
        ("Карта сайта", "map", "это дерево целиком"),
    ]),
]

TREE_STYLE = """
<style>
.tree-box { border: 1px solid #cfd8e3; border-radius: 12px; background: #fbfcfe;
            padding: 10px 12px; font-family: "Segoe UI", Arial, sans-serif; font-size: 13px;
            line-height: 1.35; overflow: auto; }
.tree-box.tall { height: 780px; }
.tree-box.middle { height: 520px; }
.tree-box details { margin: 2px 0 2px 10px; border-left: 1px dashed #cbd5e1; padding-left: 8px; }
.tree-box summary { cursor: pointer; font-weight: 600; color: #1f3b5a; padding: 2px 0;
                    list-style: none; }
.tree-box summary::-webkit-details-marker { display: none; }
.tree-box summary::before { content: "▸ "; color: #7f8c9b; }
.tree-box details[open] > summary::before { content: "▾ "; }
.tree-box .leaf { margin: 1px 0 1px 12px; }
.tree-box .leaf a { color: #1f5f9e; text-decoration: none; }
.tree-box .leaf a:hover { text-decoration: underline; }
.tree-box .num { display: inline-block; min-width: 22px; color: #8a94a0; font-size: 11px; }
.tree-box .hint { color: #8a94a0; font-size: 11.5px; }
.tree-box .root { font-weight: 700; color: #16202b; }
</style>
"""


CHART_STYLE = """
<style>
.chart-wrap { border: 1px solid #cfd8e3; border-radius: 12px; background: #fbfcfe;
              padding: 10px; overflow: auto; }
.chart-wrap.tall { height: 780px; }
.chart-wrap.middle { height: 520px; }
.chart-wrap.compact { height: auto; }
.chart { display: inline-block; min-width: 100%; font-family: "Segoe UI", Arial, sans-serif; }
.chart ul { position: relative; padding: 18px 0 0; margin: 0; list-style: none;
            display: flex; justify-content: center; }
.chart li { position: relative; padding: 18px 8px 0; text-align: center; }
.chart li::before, .chart li::after { content: ""; position: absolute; top: 0; right: 50%;
            border-top: 2px solid #9fb3c8; width: 50%; height: 18px; }
.chart li::after { right: auto; left: 50%; border-left: 2px solid #9fb3c8; }
.chart li:only-child::after, .chart li:only-child::before { display: none; }
.chart li:only-child { padding-top: 0; }
.chart li:first-child::before, .chart li:last-child::after { border: 0 none; }
.chart li:last-child::before { border-right: 2px solid #9fb3c8; border-radius: 0 8px 0 0; }
.chart li:first-child::after { border-radius: 8px 0 0 0; }
.chart ul ul::before { content: ""; position: absolute; top: 0; left: 50%;
            border-left: 2px solid #9fb3c8; width: 0; height: 18px; }
.chart .node { display: inline-block; padding: 6px 10px; border: 1px solid #8fb0d0;
            border-radius: 10px; background: #ffffff; color: #16202b; text-decoration: none;
            font-size: 12px; line-height: 1.25; min-width: 96px; }
.chart .node:hover { background: #eef5fc; border-color: #1f5f9e; }
.chart .node.root { background: #1f5f9e; color: #ffffff; border-color: #1f5f9e; font-weight: 700;
            font-size: 13px; }
.chart .node.group { background: #f2f6fb; border-style: dashed; font-weight: 600; }
.chart .node .n { display: block; font-size: 10px; color: #8a94a0; }
.chart .node.root .n { color: #d6e4f2; }
.chart .node .hint { display: block; font-size: 10px; color: #7d8794; margin-top: 2px; }
.chart.big .node { font-size: 13.5px; padding: 8px 12px; min-width: 110px; }
.chart.big .node.root { font-size: 15px; }
.chart.big .node .hint { font-size: 11px; }
</style>
"""


def _chart_node(node, only_2=None):
    """Узел схемы: блок сверху, ветви вниз (вложенные списки рисуют линии)."""
    name, key_2 = node[0], node[1]
    hint = node[2] if len(node) > 2 else ""
    children = node[3] if len(node) > 3 else []
    if only_2 and only_2 != "все" and key_2:
        record = find_page(key_2)
        if record and record[4] not in (only_2, "общее"):
            return ""
    number = page_number(key_2) if key_2 else 0
    css_class = "node root" if not children else ("node" if key_2 else "node group")
    label = _escape(name)
    tail = ('<span class="n">%s</span>' % (("страница %d" % number) if number else ""))
    if hint:
        tail += '<span class="hint">%s</span>' % _escape(hint)
    if key_2:
        block = '<a class="%s" href="?page=%s">%s%s</a>' % (css_class, _escape(key_2), label, tail)
    else:
        block = '<span class="%s">%s%s</span>' % (css_class, label, tail)
    if not children:
        return "<li>%s</li>" % block
    inner = "".join(_chart_node(child, only_2) for child in children)
    return "<li>%s<ul>%s</ul></li>" % (block, inner)


VTREE_STYLE = """
<style>
.vtree-box { border: 1px solid #cfd8e3; border-radius: 12px; background: #fbfcfe;
             padding: 10px 12px; overflow: auto; font-family: "Segoe UI", Arial, sans-serif; }
.vtree-box.tall { height: calc(100vh - 300px); min-height: 700px; width: 300px;
                  margin-left: auto; margin-right: 0; margin-top: 20px; }
.vtree-box.middle { height: 520px; }
.vtree-box.compact { height: auto; }
.vtree { font-size: 12px; line-height: 1.45; }
.vtree ul { list-style: none; margin: 0; padding-left: 12px; border-left: 1px dashed #9fb3c8; }
.vtree > ul { padding-left: 0; border-left: 0; }
.vtree li { position: relative; margin: 5px 0; }
.vtree li::before { content: ""; position: absolute; left: -16px; top: 9px; width: 12px;
                    border-top: 1px dashed #9fb3c8; }
.vtree > ul > li::before { display: none; }
.vtree .node { display: inline-block; padding: 2px 7px; border: 1px solid #8fb0d0;
               border-radius: 8px; background: #fff; color: #16202b; text-decoration: none;
               font-size: 11px; }
.vtree .node:hover { background: #eef5fc; border-color: #1f5f9e; }
.vtree .node.root { background: #1f5f9e; color: #fff; border-color: #1f5f9e; font-weight: 700; }
.vtree .node.group { background: #f2f6fb; border-style: dashed; font-weight: 600; }
.vtree .n { color: #8a94a0; font-size: 9.5px; margin-left: 4px; }
.vtree .node.root .n { color: #d6e4f2; }
.vtree .hint { display: block; font-size: 10px; color: #7d8794; }
.vtree.big { font-size: 13px; }
.vtree.big .node { font-size: 13px; padding: 5px 11px; }
.vtree.big .node.root { font-size: 14px; }
</style>
"""


def _vnode(node, only_2=None, depth=0):
    """Узел вертикального дерева: блок и его дети столбиком с линиями-ветвями."""
    name, key_2 = node[0], node[1]
    hint = node[2] if len(node) > 2 else ""
    children = node[3] if len(node) > 3 else []
    if only_2 and only_2 != "все" and key_2:
        record = find_page(key_2)
        if record and record[4] not in (only_2, "общее"):
            return ""
    number = page_number(key_2) if key_2 else 0
    css_class = "node root" if depth == 0 else ("node" if key_2 else "node group")
    label = _escape(name)
    if key_2:
        block = '<a class="%s" href="?page=%s">%s%s</a>' % (
            css_class, _escape(key_2), label,
            ('<span class="n">%d</span>' % number) if number else "")
    else:
        block = '<span class="%s">%s</span>' % (css_class, label)
    if hint and depth == 0:
        block += '<span class="hint">%s</span>' % _escape(hint)
    if not children:
        return "<li>%s</li>" % block
    inner = "".join(_vnode(child, only_2, depth + 1) for child in children)
    return "<li>%s<ul>%s</ul></li>" % (block, inner)


def chart_vertical(only=None, size="tall", big=False, title=""):
    """Вертикальное дерево: главная сверху, ветви вниз, всё влезает в узкую колонку."""
    pieces = [VTREE_STYLE, '<div class="vtree-box %s">' % size,
             '<div class="vtree%s">' % (" big" if big else "")]
    if title:
        pieces.append('<div style="font-weight:700;color:#16202b;margin:0 0 6px 2px">%s</div>'
                     % _escape(title))
    pieces.append("<ul>%s</ul>" % "".join(_vnode(top, only) for top in TREE))
    pieces.append("</div></div>")
    return "".join(pieces)


def chart_html(only=None, size="tall", big=False, title=""):
    """Схема сайта сверху вниз: главная — блок, от него ветви, у ветвей свои ветви."""
    pieces = [CHART_STYLE, '<div class="chart-wrap %s">' % size,
             '<div class="%s">' % ("chart big" if big else "chart")]
    if title:
        pieces.append('<div style="font-weight:700;color:#16202b;margin:0 0 6px 4px">%s</div>'
                     % _escape(title))
    pieces.append("<ul>%s</ul>" % "".join(_chart_node(top, only) for top in TREE))
    pieces.append("</div></div>")
    return "".join(pieces)


WIDE_STYLE = """
<style>
.wmap {
  box-sizing: border-box;
  display: flex;
  flex-direction: column;
  width: 100%;
  height: calc(100vh - 470px);
  min-height: 500px;
  padding: 4px 0 0;
  font-family: "Segoe UI", Arial, sans-serif;
  color: #16202b;
}
.wmap *, .wmap *::before, .wmap *::after { box-sizing: border-box; }
.wmap-root {
  position: relative;
  align-self: center;
  display: inline-flex;
  align-items: center;
  gap: .35em;
  padding: .32em .95em;
  background: #1f5f9e;
  border: 2px solid #1f5f9e;
  border-radius: 16px;
  box-shadow: 0 6px 16px rgba(20,40,70,.18);
  color: #ffffff !important;
  font-size: clamp(30px, 2.25vw, 42px);
  font-weight: 700;
  line-height: 1.1;
  text-decoration: none;
  white-space: nowrap;
}
.wmap-root:hover { background: #174c80; border-color: #174c80; color: #ffffff !important; }
.wmap-root::after {
  content: "";
  position: absolute;
  left: 50%;
  bottom: -27px;
  height: 27px;
  border-left: 3px solid #93a4b8;
}
.wmap-branches {
  position: relative;
  flex: 1;
  min-height: 0;
  display: grid;
  grid-template-columns: repeat(__COLS__, minmax(0, 1fr));
  gap: clamp(10px, 1.1vw, 20px);
  align-items: stretch;
  margin-top: 27px;
  padding-top: 27px;
}
.wmap-branches::before {
  content: "";
  position: absolute;
  top: 0;
  left: __SIDE__%;
  right: __SIDE__%;
  border-top: 3px solid #93a4b8;
}
.wmap-card {
  position: relative;
  min-width: 0;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: .55em;
  padding: clamp(12px, 1.15vw, 22px);
  background: #ffffff;
  border: 2px solid #cfd8e3;
  border-radius: 16px;
  box-shadow: 0 4px 12px rgba(20,40,70,.08);
  text-align: center;
  overflow: hidden;
}
.wmap-card::before {
  content: "";
  position: absolute;
  top: -29px;
  left: 50%;
  height: 29px;
  border-left: 3px solid #93a4b8;
}
.wmap-card.solo .wmap-head { font-size: clamp(26px, 2.1vw, 38px); }
.wmap-head {
  font-size: clamp(22px, 1.75vw, 32px);
  font-weight: 700;
  line-height: 1.15;
  color: #1f3b5a;
  text-decoration: none;
  overflow-wrap: anywhere;
}
a.wmap-head:hover { color: #1f5f9e; text-decoration: underline; }
.wmap-links {
  width: 100%;
  display: flex;
  flex-direction: column;
  gap: .55em;
}
.wmap-links a, .wmap-leaf {
  display: block;
  padding: .32em .45em;
  background: #fbfcfe;
  border: 1px solid #b9c9dd;
  border-radius: 10px;
  color: #16202b;
  font-size: clamp(20px, 1.45vw, 27px);
  line-height: 1.15;
  text-decoration: none;
  overflow-wrap: anywhere;
}
.wmap-links a:hover { background: #eaf1f9; border-color: #5a6b7f; }
.wmap .num {
  font-size: .78em;
  font-weight: 600;
  opacity: .72;
  margin: 0 .16em;
}
</style>
"""


def _wide_card(node):
    """Одна ветвь большой карты: заголовок и её страницы."""
    name, key_2 = node[0], node[1]
    children = node[3] if len(node) > 3 else []
    number = page_number(key_2) if key_2 else 0
    tail = ('<span class="num">%d</span>' % number) if number else ""
    if key_2:
        head = '<a class="wmap-head" href="?page=%s" target="_self">%s %s</a>' % (
            _escape(key_2), _escape(name), tail)
    else:
        head = '<span class="wmap-head">%s %s</span>' % (_escape(name), tail)
    if not children:
        return '<div class="wmap-card solo">%s</div>' % head
    links = []
    for child in children:
        child_name, child_key = child[0], child[1]
        child_number = page_number(child_key) if child_key else 0
        child_tail = ('<span class="num">%d</span>' % child_number) if child_number else ""
        if child_key:
            links.append('<a href="?page=%s" target="_self">%s %s</a>' % (
                _escape(child_key), child_tail, _escape(child_name)))
        else:
            links.append('<span class="wmap-leaf">%s %s</span>' % (
                child_tail, _escape(child_name)))
    return ('<div class="wmap-card">%s<div class="wmap-links">%s</div></div>'
            % (head, "".join(links)))


def wide_map():
    """Большая карта сайта: главная сверху, шесть ветвей в один горизонтальный ряд.

    Занимает всю оставшуюся высоту страницы «Карта сайта». Каждый блок — ссылка
    `?page=…`; подписи крупные, поэтому карта читается с расстояния.
    """
    root = TREE[0]
    branches = root[3] if len(root) > 3 else []
    count = max(1, len(branches))
    style = (WIDE_STYLE
             .replace("__COLS__", str(count))
             .replace("__SIDE__", "%.4f" % (50.0 / count)))
    root_number = page_number(root[1]) if len(root) > 1 and root[1] else 0
    body = "".join(_wide_card(node) for node in branches)
    return (style
            + '<nav class="wmap" aria-label="Карта сайта">'
            + '<a class="wmap-root" href="?page=home" target="_self">%s %s</a>'
            % (_escape(root[0]),
               ('<span class="num">%d</span>' % root_number) if root_number else "")
            + '<div class="wmap-branches">%s</div>' % body
            + '</nav>')


def _node_html(node, open_nodes, depth=0, only=None):
    """Один узел дерева: (имя, ключ, пояснение, дети?) → HTML со вложенностью."""
    name, key_2, hint = node[0], node[1], node[2] if len(node) > 2 else ""
    children = node[3] if len(node) > 3 else []
    if only and only != "все" and key_2:
        record = find_page(key_2)
        if record and record[4] not in (only, "общее"):
            children = [child for child in children
                    if (find_page(child[1]) or ("", 0, "", "", "общее"))[4] in (only, "общее")]
            if not children:
                return ""
    number = page_number(key_2) if key_2 else 0
    label = "%s%s" % (("%d " % number) if number else "", _escape(name))
    if key_2:
        label = '<a href="?page=%s">%s</a>' % (_escape(key_2), label)
    if hint:
        label += ' <span class="hint">%s</span>' % _escape(hint)
    indent = ' style="margin-left:%dpx"' % (depth * 10) if depth else ""
    if not children:
        return '<div class="leaf"%s><b>%s</b></div>' % (indent, label)
    inner = "".join(_node_html(child, open_nodes, depth + 1, only) for child in children)
    return ("<details%s%s><summary>%s</summary>%s</details>"
            % (open_nodes, indent, label, inner))


def tree_html(only=None, size="middle", open_all=True, title="Дерево сайта"):
    """Дерево сайта: узлы с раскрытием, листья — ссылки на страницы (?page=…).

    HTML вставляется прямо в страницу (не в рамку), поэтому ссылки открывают нужный
    раздел — рамка этого не позволяла.
    """
    open_nodes = " open" if open_all else ""
    pieces = [TREE_STYLE, '<div class="tree-box %s">' % size]
    if title:
        pieces.append('<div class="root">%s</div>' % _escape(title))
    for top in TREE:
        pieces.append(_node_html(top, open_nodes, 0, only))
    pieces.append("</div>")
    return "".join(pieces)


def tiles(only=None, base="?"):
    """Плитки карты: only — фильтр по роли («собственник», «ук», «общее»)."""
    pieces = []
    for key_2, number, title_name, hint, audience in PAGES:
        if only and only != "все" and audience not in (only, "общее"):
            continue
        pieces.append(
            '<a class="tile" href="%s" target="_top">'
            '<span class="num">%d</span>'
            '<span class="name">%s</span>'
            '<span class="note">%s</span>'
            '<span class="who">%s</span>'
            '</a>'
            % (_escape(base + "page=" + key_2), number, _escape(title_name),
               _escape(hint), _escape(MARKS.get(audience, "•"))))
    return "".join(pieces)


STYLE = """
* { box-sizing: border-box; }
body { margin: 0; background: #eef1f5; font-family: "Segoe UI", Arial, sans-serif;
       color: #16202b; }
.wrap { padding: 16px; }
.head { display: flex; justify-content: space-between; align-items: baseline; margin-bottom: 12px; }
.head h2 { margin: 0; font-size: 18px; }
.head .legend { font-size: 12px; color: #5b6672; }
.grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(168px, 1fr)); gap: 12px; }
.tile { position: relative; display: flex; flex-direction: column; gap: 4px; min-height: 116px;
        background: #fff; border: 1px solid #cfd8e3; border-radius: 12px; padding: 12px 12px 10px;
        text-decoration: none; color: inherit; transition: box-shadow .12s, transform .12s; }
.tile:hover { box-shadow: 0 6px 16px rgba(20,40,70,.14); transform: translateY(-1px);
              border-color: #8fb0d0; }
.num { position: absolute; top: 8px; right: 10px; background: #1f5f9e; color: #fff;
       font-size: 12px; font-weight: 700; border-radius: 8px; padding: 1px 7px; }
.name { font-size: 14px; font-weight: 700; padding-right: 34px; line-height: 1.25; }
.note { font-size: 11.5px; color: #5b6672; line-height: 1.3; }
.who { margin-top: auto; font-size: 10.5px; color: #8a94a0; }
"""

PAGE = """<!DOCTYPE html><html lang="ru"><head><meta charset="utf-8"><title>__TITLE__</title>
<style>__STYLE__</style></head><body><div class="wrap">
<div class="head"><h2>__TITLE__</h2><div class="legend">__LEGEND__</div></div>
<div class="grid">__TILES__</div></div></body></html>"""


def map_html(only=None, title="Карта сайта — все страницы"):
    """Готовая карта сайта одной страницей."""
    labels = {"собственник": "собственник", "ук": "управляющая компания", "общее": "общее"}
    if only and only in labels:
        hint = "страницы для: %s (и общие)" % labels[only]
    else:
        hint = "УК — управляющая компания · С — собственник · • — общее"
    return (PAGE.replace("__TITLE__", _escape(title))
                .replace("__STYLE__", STYLE)
                .replace("__LEGEND__", _escape(hint))
                .replace("__TILES__", tiles(only)))


if __name__ == "__main__":
    import sys                               # noqa: PLC0415

    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    print("страниц на карте:", len(PAGES))
    for key_2, number, title_name, hint, audience in PAGES:
        print("   %2d  %-10s %-24s %-12s %s" % (number, key_2, title_name, audience, hint))
    markup = map_html()
    print("\nHTML карты:", len(markup), "знаков, плиток:", markup.count('class="tile"'))



