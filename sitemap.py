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

VERSION = 4

# ключ, номер, название, короткое пояснение, кому (собственник / УК / общее)
PAGES = [
    ("home", 1, "Главная", "документы, законы, учёт — один экран", "общее"),
    ("doc", 2, "Документ", "фото или файл → поля, проверка кодов, карточка", "общее"),
    ("laws", 3, "Законы", "8 документов: читалка, титул, бланки", "общее"),
    ("law", 4, "Закон целиком", "открывается из карточки закона", "общее"),
    ("blanks", 5, "Бланки приложений", "лист A4, скачать PDF или HTML", "общее"),
    ("owner", 6, "Собственник", "сколько придёт за месяц и сходится ли квитанция", "собственник"),
    ("calc", 7, "Расчёт за месяц", "формулы ПП 354, тарифы, доп. услуги", "собственник"),
    ("check", 8, "Сверка квитанции", "фото квитанции против расчёта", "собственник"),
    ("claim", 9, "Заявление", "бланк по расхождению, печать", "собственник"),
    ("uk", 10, "Управляющая компания", "начисления, квитанции, обращения", "ук"),
    ("tariffs", 11, "Тарифы и нормативы", "только официальные источники со ссылками", "общее"),
    ("glossary", 12, "Сокращения", "библиотека сокращений и расшифровок", "общее"),
    ("about", 13, "О приложении", "как устроено, что умеет, границы", "общее"),
    ("map", 14, "Карта сайта", "эта страница", "общее"),
]

ЗНАЧКИ = {"собственник": "С", "ук": "УК", "общее": "•"}


def _escape(text):
    return html.escape(str(text or ""))


def find_page(key):
    """Страница по ключу: (ключ, номер, название, пояснение, кому)."""
    for запись in PAGES:
        if запись[0] == key:
            return запись
    return None


def page_number(key):
    страница = find_page(key)
    return страница[1] if страница else 0


# Дерево сайта: от главной вниз. Каждый узел — группа, каждый лист — страница.
TREE = [
    ("Главная", "home", "точка входа: заголовок, разделы, карта справа", [
        ("Работа с документами", None, "", [
            ("Документ", "doc", "фото или файл → поля, коды, карточка"),
            ("Бланки приложений", "blanks", "лист A4 из приложения закона"),
        ]),
        ("Законы", None, "", [
            ("Все законы", "laws", "8 документов: читалка, титул, бланки"),
            ("Закон целиком", "law", "открывается из карточки"),
        ]),
        ("Собственник", "owner", "сколько придёт за месяц", [
            ("Расчёт за месяц", "calc", "формулы ПП 354 и тарифы"),
            ("Сверка квитанции", "check", "фото квитанции против расчёта"),
            ("Заявление", "claim", "бланк по расхождению"),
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


def _leaf_links(only=None):
    """Ссылки-листья: чтобы работали из обычной страницы, а не из рамки."""
    return None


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


def _chart_node(узел, только=None):
    """Узел схемы: блок сверху, ветви вниз (вложенные списки рисуют линии)."""
    имя, ключ = узел[0], узел[1]
    пояснение = узел[2] if len(узел) > 2 else ""
    дети = узел[3] if len(узел) > 3 else []
    if только and только != "все" and ключ:
        запись = find_page(ключ)
        if запись and запись[4] not in (только, "общее"):
            return ""
    номер = page_number(ключ) if ключ else 0
    класс = "node root" if not дети else ("node" if ключ else "node group")
    подпись = _escape(имя)
    хвост = ('<span class="n">%s</span>' % (("страница %d" % номер) if номер else ""))
    if пояснение:
        хвост += '<span class="hint">%s</span>' % _escape(пояснение)
    if ключ:
        блок = '<a class="%s" href="?page=%s">%s%s</a>' % (класс, _escape(ключ), подпись, хвост)
    else:
        блок = '<span class="%s">%s%s</span>' % (класс, подпись, хвост)
    if not дети:
        return "<li>%s</li>" % блок
    внутренность = "".join(_chart_node(дитя, только) for дитя in дети)
    return "<li>%s<ul>%s</ul></li>" % (блок, внутренность)


def chart_html(only=None, size="tall", big=False, title=""):
    """Схема сайта сверху вниз: главная — блок, от него ветви, у ветвей свои ветви."""
    куски = [CHART_STYLE, '<div class="chart-wrap %s">' % size,
             '<div class="%s">' % ("chart big" if big else "chart")]
    if title:
        куски.append('<div style="font-weight:700;color:#16202b;margin:0 0 6px 4px">%s</div>'
                     % _escape(title))
    куски.append("<ul>%s</ul>" % "".join(_chart_node(верх, only) for верх in TREE))
    куски.append("</div></div>")
    return "".join(куски)


def _node_html(узел, открыто, глубина=0, only=None):
    """Один узел дерева: (имя, ключ, пояснение, дети?) → HTML со вложенностью."""
    имя, ключ, пояснение = узел[0], узел[1], узел[2] if len(узел) > 2 else ""
    дети = узел[3] if len(узел) > 3 else []
    if only and only != "все" and ключ:
        запись = find_page(ключ)
        if запись and запись[4] not in (only, "общее"):
            дети = [дитя for дитя in дети
                    if (find_page(дитя[1]) or ("", 0, "", "", "общее"))[4] in (only, "общее")]
            if not дети:
                return ""
    номер = page_number(ключ) if ключ else 0
    подпись = "%s%s" % (("%d " % номер) if номер else "", _escape(имя))
    if ключ:
        подпись = '<a href="?page=%s">%s</a>' % (_escape(ключ), подпись)
    if пояснение:
        подпись += ' <span class="hint">%s</span>' % _escape(пояснение)
    отступ = ' style="margin-left:%dpx"' % (глубина * 10) if глубина else ""
    if not дети:
        return '<div class="leaf"%s><b>%s</b></div>' % (отступ, подпись)
    внутренность = "".join(_node_html(дитя, открыто, глубина + 1, only) for дитя in дети)
    return ("<details%s%s><summary>%s</summary>%s</details>"
            % (открыто, отступ, подпись, внутренность))


def tree_html(only=None, size="middle", open_all=True, title="Дерево сайта"):
    """Дерево сайта: узлы с раскрытием, листья — ссылки на страницы (?page=…).

    HTML вставляется прямо в страницу (не в рамку), поэтому ссылки открывают нужный
    раздел — рамка этого не позволяла.
    """
    открыто = " open" if open_all else ""
    куски = [TREE_STYLE, '<div class="tree-box %s">' % size]
    if title:
        куски.append('<div class="root">%s</div>' % _escape(title))
    for верх in TREE:
        куски.append(_node_html(верх, открыто, 0, only))
    куски.append("</div>")
    return "".join(куски)


def tiles(only=None, base="?"):
    """Плитки карты: only — фильтр по роли («собственник», «ук», «общее»)."""
    куски = []
    for ключ, номер, название, пояснение, кому in PAGES:
        if only and only != "все" and кому not in (only, "общее"):
            continue
        куски.append(
            '<a class="tile" href="%s" target="_top">'
            '<span class="num">%d</span>'
            '<span class="name">%s</span>'
            '<span class="note">%s</span>'
            '<span class="who">%s</span>'
            '</a>'
            % (_escape(base + "page=" + ключ), номер, _escape(название),
               _escape(пояснение), _escape(ЗНАЧКИ.get(кому, "•"))))
    return "".join(куски)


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
    подписи = {"собственник": "собственник", "ук": "управляющая компания", "общее": "общее"}
    if only and only in подписи:
        пояснение = "страницы для: %s (и общие)" % подписи[only]
    else:
        пояснение = "УК — управляющая компания · С — собственник · • — общее"
    return (PAGE.replace("__TITLE__", _escape(title))
                .replace("__STYLE__", STYLE)
                .replace("__LEGEND__", _escape(пояснение))
                .replace("__TILES__", tiles(only)))


if __name__ == "__main__":
    import sys                               # noqa: PLC0415

    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    print("страниц на карте:", len(PAGES))
    for ключ, номер, название, пояснение, кому in PAGES:
        print("   %2d  %-10s %-24s %-12s %s" % (номер, ключ, название, кому, пояснение))
    разметка = map_html()
    print("\nHTML карты:", len(разметка), "знаков, плиток:", разметка.count('class="tile"'))


