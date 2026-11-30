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
