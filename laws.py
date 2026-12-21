# -*- coding: utf-8 -*-
r"""LAWS — законы, по которым идёт поиск: карточка, первый лист, любой лист (25.11.2026).

Зачем модуль: пользователь должен видеть, **по каким законам** отвечает программа.
Поэтому у каждого закона есть маленькая карточка (первый лист с грифом) и полный просмотр —
как в бумажной папке.

Что где лежит:
    data/laws/pp_170_2003.pdf            — Правила № 170 (90 листов)
    data/laws/pp_290_2013.pdf            — ПП РФ № 290 (19 листов)
    data/laws/order_energy_2234_2024.pdf — Приказ Минэнерго № 2234 (144 листа)
    data/laws/*.txt                      — официальные тексты без скана

Правило: имена файлов латиницей; русские названия — в подписях и в данных базы знаний.
Текст рисует браузер, а не картинка, — поэтому кириллица видна на любой машине,
где бы приложение ни запустили.
"""
import os
import re

import settings

LAWS_DIR = os.path.join(settings.data_dir(), "laws")

# Порядок карточек на экране: сначала жилищные правила, потом персональные данные.
CATALOG = [
    {"label": "Правила № 170 от 27.09.2003", "file": "pp_170_2003.txt", "kind": "text",
     "short": "Правила № 170", "topic": "эксплуатация жилфонда",
     "scan": "pp_170_2003_ed2015.pdf",
     "scan_note": "скан редакции 2015 года — для вида официального бланка"},
    {"label": "ПП РФ № 491 от 13.08.2006 (ред. 26.09.2026)", "file": "pp_491_2006.txt",
     "kind": "text", "short": "ПП РФ № 491", "topic": "общее имущество"},
    {"label": "ПП РФ № 354 от 06.05.2011 (ред. 24.07.2026)",
     "file": "pp_354_2011.txt", "kind": "text", "short": "ПП РФ № 354",
     "topic": "коммунальные услуги"},
    {"label": "ПП РФ № 290 от 03.04.2013 (ред. 07.03.2025)", "file": "pp_290_2013.txt",
     "kind": "text", "short": "ПП РФ № 290", "topic": "минимальный перечень работ",
     "scan": "pp_290_2013.pdf",
     "scan_note": "скан для вида; в его текстовом слое служебные строки сайта попадают внутрь пунктов"},
    {"label": "Правила № 410 от 14.05.2013 (ред. с 01.03.2026)", "file": "rules_410_2013.txt",
     "kind": "text", "short": "Правила № 410", "topic": "газовое оборудование"},
    {"label": "Приказ Минэнерго № 2234 от 13.11.2024", "file": "order_energy_2234_2024.txt",
     "kind": "text", "short": "Приказ Минэнерго № 2234", "topic": "готовность к отопительному сезону",
     "scan": "order_energy_2234_2024.pdf",
     "scan_note": "скан приказа с листами приложений"},
    {"label": "Приказ Минстроя № 726/пр от 20.11.2025", "file": "order_construction_726_2025.txt",
     "kind": "text", "short": "Приказ Минстроя № 726/пр", "topic": "паспорт готовности",
     "scan": "order_construction_726_2025_official.pdf",
     "scan_note": "официальный документ приказа с сайта ведомства"},
    {"label": "152-ФЗ от 27.07.2006 (ред. 26.07.2026)", "file": "fz_152_2006.txt",
     "kind": "text", "short": "152-ФЗ", "topic": "персональные данные"},
    {"label": "ЖК РФ от 29.12.2004 (ред. 30.11.2026)", "file": "zhk_rf_2004.txt",
     "kind": "text", "short": "ЖК РФ", "topic": "структура платы"},
]


def path_of(entry):
    """Полный путь к файлу закона."""
    return os.path.join(LAWS_DIR, entry["file"])


def entry_by_file(file_name):
    """Закон по имени файла."""
    for entry in CATALOG:
        if entry["file"] == file_name:
            return entry
    return None


EMBLEM_FILE = os.path.join(LAWS_DIR, "emblem_ru.png")

# Полные названия издателей — так они напечатаны в самих документах.
ISSUER_FULL_NAMES = {
    "госстро": "Государственный комитет Российской Федерации по строительству "
               "и жилищно-коммунальному комплексу",
    "правительств": "Правительство Российской Федерации",
    "минэнерго": "Министерство энергетики Российской Федерации",
    "минстрой": "Министерство строительства и жилищно-коммунального хозяйства "
                "Российской Федерации",
    "федеральный закон": "Российская Федерация",
}

# Что не взять из самого файла (дата словами, ссылка на источник) — берём из самих документов.
NO_BRAND_SOURCE = "официальный текст в комплекте программы"
PROFILES = {
    "pp_170_2003.txt": {
        "doc_type": "Постановление",
        "issuer": "Государственный комитет Российской Федерации по строительству "
                  "и жилищно-коммунальному комплексу",
        "date": "27.09.2003",
        "number": "170",
        "title": "Об утверждении Правил и норм технической эксплуатации жилищного фонда",
        "registered": "№ 5176 от 15.10.2003",
        "revision": "с изменениями от 22.06.2022 (действующая)",
        "source": "официальный текст в комплекте программы (Бюллетень нормативных актов федеральных органов исполнительной власти, 2003, № 47)",
    },
    "pp_491_2006.txt": {
        "title": "Об утверждении Правил содержания общего имущества в многоквартирном доме и Правил изменения размера платы за содержание жилого помещения в случае оказания услуг и выполнения работ по управлению, содержанию и ремонту общего имущества в многоквартирном доме ненадлежащего качества и (или) с перерывами, превышающими установленную продолжительность",
        "source": "официальный текст в комплекте программы",
    },
    "pp_354_2011.txt": {
        "title": "О предоставлении коммунальных услуг собственникам и пользователям помещений в многоквартирных домах и жилых домов",
        "source": "http://pravo.gov.ru/proxy/ips/?docbody=&nd=102147807",
    },
    # ключ — имя файла каталога (файл .txt, а не скан .pdf): иначе профиль не находится
    "pp_290_2013.txt": {
        "source": NO_BRAND_SOURCE,
    },
    "rules_410_2013.txt": {
        "title": "О мерах по обеспечению безопасности при использовании и содержании внутридомового и внутриквартирного газового оборудования",
        "source": "официальный текст в комплекте программы",
    },
    "order_energy_2234_2024.txt": {
        "registered": "№ 80417 от 29.11.2024",
        "effective": "1 марта 2025 г., действует до 1 марта 2031 г.",
        "source": NO_BRAND_SOURCE,
    },
    "order_construction_726_2025.txt": {
        "doc_type": "Приказ",
        "issuer": "Министерство строительства и жилищно-коммунального хозяйства "
                  "Российской Федерации",
        "date": "20.11.2025",
        "number": "726/пр",
        "title": "Об утверждении форм электронных паспортов многоквартирного дома и жилого "
                 "дома, порядка их формирования и состава включаемых в них сведений",
        "registered": "№ 84377 от 28.11.2025",
        "effective": "с 1 марта 2026 г.",
        "revision": "20.11.2025 (единственная редакция)",
        "source": "официальный текст в комплекте программы",
    },
    "fz_152_2006.txt": {
        "doc_type": "Федеральный закон",
        "issuer": "Российская Федерация",
        "date": "27.07.2006",
        "number": "152-ФЗ",
        "title": "О персональных данных",
        "adopted": "Государственной Думой — 8 июля 2006 года; "
                   "Советом Федерации — 14 июля 2006 года",
        "source": "официальный текст в комплекте программы",
    },
    "zhk_rf_2004.txt": {
        "doc_type": "Кодекс",
        "issuer": "Российская Федерация",
        "date": "29.12.2004",
        "number": "188-ФЗ",
        "title": "Жилищный кодекс Российской Федерации",
        "revision": "30.11.2026 (Федеральный закон № 357-ФЗ)",
        "source": "http://ips.pravo.gov.ru/api/ips/legislation/document"
                  "?nd=1000000000102090645&target_format=html",
    },
}


def emblem_data_url():
    """Герб России для титульного листа — файл рядом, без интернета."""
    import base64                             # noqa: PLC0415

    if not os.path.exists(EMBLEM_FILE):
        return ""
    with open(EMBLEM_FILE, "rb") as handle:
        return "data:image/png;base64," + base64.b64encode(handle.read()).decode("ascii")


def document_head(entry, size=1800):
    """Первые строки документа — из них берутся реквизиты."""
    import html as _html                      # noqa: PLC0415

    if entry["kind"] == "pdf":
        try:
            import pymupdf                    # noqa: PLC0415

            document = pymupdf.open(path_of(entry))
            try:
                text_value = document[0].get_text() or ""
            finally:
                document.close()
        except Exception:      # noqa: BLE001
            text_value = ""
    else:
        text_value = full_text(entry)
    return _html.unescape(" ".join(text_value.split())[:size])


ACTUALITY_FILE = os.path.join(LAWS_DIR, "actuality.json")
REQUISITES_FILE = os.path.join(LAWS_DIR, "requisites.json")


_REQUISITES_CACHE = {}


def requisites(file_name):
    """Реквизиты и печатные формы с сайта-источника (файл рядом с законами).

    Результат запоминается по времени изменения файла: реквизиты запрашиваются
    на каждую карточку и на каждый титульный лист.
    """
    import json                               # noqa: PLC0415

    if not os.path.exists(REQUISITES_FILE):
        return {}
    key = (file_name, os.path.getmtime(REQUISITES_FILE))
    if key in _REQUISITES_CACHE:
        return _REQUISITES_CACHE[key]
    try:
        with open(REQUISITES_FILE, encoding="utf-8") as handle:
            data = json.load(handle)
    except Exception:      # noqa: BLE001
        return {}
    result = data.get(file_name, {}) or {}
    _REQUISITES_CACHE[key] = result
    return result


def forms(file_name):
    """Печатные формы, утверждённые документом: название, страница формы, ссылка на скачивание."""
    return requisites(file_name).get("forms", []) or []


def document_forms(file_name, limit=8):
    """Где сам закон требует оформить документ (акт, журнал, уведомление) — из `data/forms.json`.

    Собрано правилом из текста закона (разовым скриптом), цитаты дословные.
    Возвращает список {clause, form, line, quote}.
    """
    import json                               # noqa: PLC0415

    if file_name in _FORMS_CACHE:
        items = _FORMS_CACHE[file_name]
    else:
        path_2 = os.path.join(LAWS_DIR, "..", "forms.json")
        items = []
        if os.path.exists(path_2):
            try:
                with open(path_2, encoding="utf-8") as handle:
                    data_2 = json.load(handle)
                items = [item for item in data_2.get("items", [])
                         if item.get("file") == file_name]
            except Exception:      # noqa: BLE001
                items = []
        _FORMS_CACHE[file_name] = items
    return items[:limit]


def document_forms_count(file_name):
    """Сколько всего мест в законе, где требуется оформить документ."""
    document_forms(file_name, limit=10**6)
    return len(_FORMS_CACHE.get(file_name, []))


_FORMS_CACHE = {}


def actuality():
    """Итоги проверки актуальности редакций: файл рядом с законами."""
    import json                               # noqa: PLC0415

    if not os.path.exists(ACTUALITY_FILE):
        return {}
    try:
        with open(ACTUALITY_FILE, encoding="utf-8") as handle:
            return json.load(handle)
    except Exception:      # noqa: BLE001
        return {}


def actuality_rows(entry):
    """Строки «актуальность» для реквизитов: что известно и откуда."""
    actuality_data = actuality()
    law_map = actuality_data.get("laws", {})
    law_entry = law_map.get(entry["file"])
    if not law_entry:
        return [("Проверка актуальности",
                 "не проверялась: запустите проверку по открытым правовым базам")]
    return [
        ("Проверка актуальности", "%s (проверено %s)"
         % (law_entry.get("verdict", "нет данных"), actuality_data.get("checked", "—"))),
        ("Действующая редакция по источнику",
         "%s — %s" % (law_entry.get("latest_revision", "—"), law_entry.get("source", "—"))),
        ("Как проверено",
         "сравнение дат редакций: в комплекте %s, в открытой базе %s"
         % (law_entry.get("our_revision", "—"), law_entry.get("latest_revision", "—"))),
    ]


def actuality_summary():
    """Короткая сводка для подписи на экране: сколько законов проверено и актуально."""
    actuality_data = actuality()
    return {"checked": actuality_data.get("checked", ""), "ok": actuality_data.get("ok", 0),
            "possible": actuality_data.get("possible", 0)}


def details(entry):
    """Реквизиты документа: что найдено в самом файле, что взято из профиля."""
    head = document_head(entry)
    profile = PROFILES.get(entry["file"], {})
    rows = []

    main = re.search(r"(Федеральный закон|Постановление|Приказ|Правила)\s+"
                     r"([^\n]{0,60}?)\s+от\s+(\d{2}\.\d{2}\.\d{4})\s+N\s*([^\s(]{1,12})", head)
    doc_type = main.group(1) if main else ""
    issuer = main.group(2).strip() if main else ""
    date = main.group(3) if main else ""
    number = main.group(4) if main else ""

    if not doc_type:
        first = (document_head(entry, 300).split(" — ")[0]).strip()
        doc_type = first.split(" ")[0] if first else ""

    issuer_full = ""
    for key, name in ISSUER_FULL_NAMES.items():
        if key in (issuer or "").lower() or key in doc_type.lower():
            issuer_full = name
            break
    if not issuer_full and issuer:
        issuer_full = issuer

    title = ""
    found_title = re.search(r'"([^"]{10,400})"', head)
    if found_title:
        title = found_title.group(1).strip()
    else:
        cap_lines = re.findall(r"(О [А-ЯЁ][А-ЯЁ ,\-]{10,120})", head)
        if cap_lines:
            title = cap_lines[0].strip()

    revision = ""
    found_revision = re.search(r"ред\.\s*(?:от|с)\s*(\d{2}\.\d{2}\.\d{4})", head)
    if found_revision:
        revision = found_revision.group(1)

    registered = ""
    found_registration = re.search(
        r"Зарегистрирован\w*\s+в\s+Минюсте\s+([А-Яа-яЁё.\s]{0,20}?)\s*(\d{2}\.\d{2}\.\d{4})\s+N\s*([\dА-Яа-я/]+)",
        head)
    if found_registration:
        registered = "№ %s от %s" % (found_registration.group(3), found_registration.group(2))

    effective = ""
    found_effective = re.search(r"вступает в силу([^.]{0,90})", head)
    if found_effective:
        effective = found_effective.group(1).strip(" .,")

    adopted = ""
    duma = re.search(r"Принят\s+Государственной Думой\s+(\d{1,2}\s+[а-яА-Я]+\s+\d{4})", head)
    council = re.search(r"Одобрен\s+Советом Федерации\s+(\d{1,2}\s+[а-яА-Я]+\s+\d{4})", head)
    if duma or council:
        adopted = "; ".join(piece for piece in (
            ("Государственной Думой — " + duma.group(1)) if duma else "",
            ("Советом Федерации — " + council.group(1)) if council else "") if piece)

    source = ""
    found_source = re.search(r"https?://[^\s)\"]+", full_text(entry))
    if found_source:
        source = found_source.group(0)

    # профиль важнее догадки: там значения, переписанные из самого документа
    doc_type = profile.get("doc_type", doc_type)
    issuer_full = profile.get("issuer", issuer_full)
    date = profile.get("date", date)
    number = profile.get("number", number)
    title = profile.get("title", title)
    registered = profile.get("registered", registered)
    effective = profile.get("effective", effective)
    adopted = profile.get("adopted", adopted)
    source = profile.get("source", source)
    revision = profile.get("revision", revision)

    missing = "в комплекте не указано"
    source_info = requisites(entry["file"]).get("requisites", {}) or {}

    rows.append(("Вид документа", source_info.get("Вид") or (doc_type + " " + issuer).strip()
                 or missing))
    rows.append(("Издатель (полное название)", issuer_full or missing))
    rows.append(("Кем принят (издан)", source_info.get("Принят") or adopted or issuer_full
                 or missing))
    rows.append(("Дата и номер", source_info.get("Номер")
                 and "от %s № %s" % (date or (source_info.get("Принят", "").split()[-1]),
                                     source_info.get("Номер"))
                 or (("от %s № %s" % (date, number)).strip() if date else missing)))
    rows.append(("Название", title or missing))
    source_revision = "" if profile.get("revision") else source_info.get("Редакция от", "")
    if source_revision:
        revision = source_revision
        if source_info.get("Дата начала действия"):
            revision += " (действует с %s)" % source_info["Дата начала действия"]
    rows.append(("Редакция", revision or "по базе знаний: см. название карточки"))
    registration = ""
    if source_info.get("Номер регистрации в Минюсте"):
        registration = "№ %s" % source_info["Номер регистрации в Минюсте"]
    if source_info.get("Зарегистрирован в Минюсте"):
        registration += " от %s" % source_info["Зарегистрирован в Минюсте"]
    rows.append(("Зарегистрировано в Минюсте", registration.strip() or registered or missing))
    if source_info.get("Статус"):
        rows.append(("Статус документа", source_info["Статус"]))
    if source_info.get("Опубликован"):
        rows.append(("Опубликован", source_info["Опубликован"]))
    rows.append(("Вступает в силу", effective or source_info.get("Дата вступления в силу")
                 or missing))
    rows.append(("Источник текста", source or missing))
    if entry["kind"] == "pdf":
        rows.append(("Объём в комплекте", "скан, %d листов" % page_count(entry)))
    else:
        dimensions = text_size(entry)
        rows.append(("Объём в комплекте",
                     "официальный текст, %d строк, %d знаков"
                     % (dimensions["lines"], dimensions["chars"])))
    rows.append(("Файл в комплекте", entry["file"]))
    if entry.get("scan"):
        rows.append(("Дополнительно", "%s (%s)" % (entry["scan"], entry.get("scan_note", ""))))
    for name, value in actuality_rows(entry):
        rows.append((name, value))
    return {"rows": rows, "doc_type": doc_type, "issuer": issuer_full, "date": date,
            "number": number, "title": title, "revision": revision}


HEADING_PATTERNS = (
    re.compile(r"^[IVXLC]{1,6}\.\s+[А-ЯЁ].{2,80}$"),
    re.compile(r"^Глава\s+\d+.{0,80}$"),
    re.compile(r"^Статья\s+\d+.{0,80}$"),
    re.compile(r"^Раздел\s+[IVXLC0-9]+.{0,70}$"),
    re.compile(r"^Приложение\s*(?:N|№)\s*\d+.{0,70}$"),
)
TABLE_HEADING_PATTERN = re.compile(r"^Таблица\s+\d+.{0,60}$")
LOOSE_HEADING_PATTERN = re.compile(r"^\d{1,2}\.\s+[А-ЯЁ][^.]{3,80}$")

FORM_PATTERNS = (
    re.compile(r"^(?:ЖУРНАЛ|Журнал)\b.{0,90}$"),
    re.compile(r"^(?:ФОРМА|Форма)\s*(?:N|№)?\s*\S*.{0,70}$"),
    re.compile(r"^(?:АКТ|Акт)\s+[а-яё].{0,80}$"),
    re.compile(r"^(?:ПАСПОРТ|Паспорт)\s+[а-яё].{0,70}$"),
    re.compile(r"^(?:ОЦЕНОЧНЫЙ ЛИСТ|Оценочный лист).{0,70}$"),
    re.compile(r"^ТАБЛИЦА\s*(?:N|№)?\s*\d*.{0,50}$"),
)
FORM_WEIGHT = (("журнал", 0), ("форма", 1), ("акт", 2), ("паспорт", 3), ("оценочный", 4),
               ("таблица", 5))

# Служебные строки сайтов-источников: не разделы закона.
ARTIFACT_PATTERN = re.compile(r"искового заявления|Судебные и нормативные акты|КонсультантПлюс|"
                              r"consultant\.ru|Дата сохранения|предоставлен КонсультантПлюс")


def _page_texts(entry):
    """Текст по листам: для скана — из самого PDF, для текста — по строкам."""
    if entry["kind"] != "pdf":
        return [(index + 1, line) for index, line in enumerate(text_lines(entry))]
    import pymupdf                            # noqa: PLC0415

    result = []
    document = pymupdf.open(path_of(entry))
    try:
        for number, sheet in enumerate(document, 1):
            for line in (sheet.get_text() or "").splitlines():
                cleaned = " ".join(line.split())
                if cleaned:
                    result.append((number, cleaned))
    finally:
        document.close()
    return result


def _collect(entry, patterns, limit, allow_loose=False, allow_tables=False):
    """Собрать заголовки: строгие образцы, при нехватке — таблицы и нумерованные пункты."""
    strict, tables, loose, seen = [], [], [], set()
    for position, line in _page_texts(entry):
        if len(line) > 120 or ARTIFACT_PATTERN.search(line):
            continue
        key = line.lower()
        if key in seen:
            continue
        if any(pattern.match(line) for pattern in patterns):
            seen.add(key)
            strict.append({"title": line, "position": position,
                           "is_page": entry["kind"] == "pdf"})
        elif allow_tables and TABLE_HEADING_PATTERN.match(line):
            seen.add(key)
            tables.append({"title": line, "position": position,
                           "is_page": entry["kind"] == "pdf"})
        elif allow_loose and LOOSE_HEADING_PATTERN.match(line):
            seen.add(key)
            loose.append({"title": line, "position": position, "is_page": False})
        if len(strict) >= limit:
            break
    items = list(strict)
    if allow_tables and len(items) < 3:
        items += tables
    if allow_loose and len(items) < 4:
        items += loose
    items.sort(key=lambda item: item["position"])
    return items[:limit]


def contents(entry, limit=40):
    """Оглавление: разделы, главы, статьи и приложения с номером листа или строки."""
    return _collect(entry, HEADING_PATTERNS, limit, allow_loose=True, allow_tables=True)


def printed_forms(entry, limit=16):
    """Печатные формы внутри документа: журналы, акты, паспорта, таблицы, приложения."""
    items = _collect(entry, FORM_PATTERNS, limit * 2, allow_loose=False)

    def weight(item):
        lowered = item["title"].lower()
        for prefix, number in FORM_WEIGHT:
            if lowered.startswith(prefix):
                return (number, item["position"])
        return (9, item["position"])

    items.sort(key=weight)
    return items[:limit]


def catalog(records=None):
    """Карточки законов с числом пунктов в базе. records — записи базы знаний."""
    result = []
    for entry in CATALOG:
        item = dict(entry)
        item["path"] = path_of(entry)
        item["exists"] = os.path.exists(item["path"])
        item["clauses"] = [record.get("clause", "") for record in (records or [])
                           if record.get("document") == entry["label"]]
        item["clause_count"] = len(item["clauses"])
        result.append(item)
    return result


def page_count(entry):
    """Сколько листов в скане. Для официального текста — 0 (текст листается прокруткой)."""
    if entry["kind"] != "pdf" or not os.path.exists(path_of(entry)):
        return 0
    try:
        import pymupdf                        # noqa: PLC0415

        document = pymupdf.open(path_of(entry))
        try:
            return document.page_count
        finally:
            document.close()
    except Exception:      # noqa: BLE001
        return 0


JUNK_TEXT_PATTERN = re.compile(r"^(?:[\\()\[\]{}]{1,6}|\\ql|[a-zA-Z]{1,4}|"
                               r"Страница\s+\d+\s+из\s+\d+|"
                               r"надежн\w*\s+правов\w*\s+поддержк\w*)$", re.IGNORECASE)


def _is_junk(text):
    """Служебный мусор поставщика текста: пустые строки и обрывки без смысла."""
    stripped = (text or "").strip()
    if not stripped:
        return True
    if stripped.isdigit() or any("а" <= letter.lower() <= "я" for letter in stripped):
        return False                     # числа и русский текст — это документ, не мусор
    return bool(JUNK_TEXT_PATTERN.match(stripped))


def _stamp_rects(page):
    """Рамки рекламных штампов на листе: строки-мусор и логотип в полях.

    Логотип поставщика нарисован фигурами и картинкой, поэтому его ищем среди рисунков
    и картинок в верхней и нижней полосе. Настоящий текст закона под рамку не попадает:
    если рисунок задевает живую строку — не трогаем.
    """
    height = page.rect.height
    top_band = height * 0.12
    bottom_band = height * 0.88
    first_page_band = height * 0.70 if page.number == 0 else bottom_band

    def in_band(box):
        if (box[3] <= top_band) or (box[1] >= bottom_band) or (box[1] >= first_page_band):
            return True
        # на первом листе поставщик ставит крупный логотип выше текста документа
        return page.number == 0 and box[3] <= height * 0.34

    genuine, junk = [], []
    for block in page.get_text("dict")["blocks"]:
        for line in block.get("lines", []):
            text = " ".join(span["text"] for span in line["spans"]).strip()
            box = line["bbox"]
            if text and ARTIFACT_PATTERN.search(text):
                junk.append(box)                 # рекламная подпись — стираем где бы ни была
            elif _is_junk(text) and in_band(box):
                junk.append(box)                 # мусор в полях листа
            else:
                genuine.append(box)

    def overlaps_genuine(box):
        left, top, right, bottom = box
        for other in genuine:
            if left < other[2] and right > other[0] and top < other[3] and bottom > other[1]:
                return True
        return False

    boxes = [list(box) for box in junk]
    for drawing in page.get_drawings():
        box = drawing["rect"]
        if in_band((box.x0, box.y0, box.x1, box.y1)) and \
                not overlaps_genuine((box.x0, box.y0, box.x1, box.y1)):
            boxes.append([box.x0, box.y0, box.x1, box.y1])
    pixel_boxes = []
    for picture in page.get_images(full=True):
        for box in page.get_image_rects(picture[0]):
            if in_band((box.x0, box.y0, box.x1, box.y1)) and \
                    not overlaps_genuine((box.x0, box.y0, box.x1, box.y1)):
                pixel_boxes.append([box.x0, box.y0, box.x1, box.y1])
                boxes.append([box.x0, box.y0, box.x1, box.y1])
    return boxes, pixel_boxes


def redact_page_stamps(page):
    """Закрасить рекламные штампы белым — это не текст закона.

    Логотип поставщика бывает нарисован фигурами и картинкой, поэтому убираем и текст,
    и рисунки, и картинки в полях листа: `PDF_REDACT_LINE_ART_REMOVE_IF_COVERED` стирает
    векторную графику, `PDF_REDACT_IMAGE_REMOVE` — картинку под нашей рамкой.
    """
    import pymupdf                            # noqa: PLC0415

    boxes, pixel_boxes = _stamp_rects(page)
    for left, top, right, bottom in boxes:
        rect = pymupdf.Rect(left - 1, top - 1, right + 1, bottom + 1)
        page.add_redact_annot(rect, fill=(1, 1, 1))
    if not boxes:
        return 0
    options = {}
    if hasattr(pymupdf, "PDF_REDACT_LINE_ART_REMOVE_IF_COVERED"):
        options["graphics"] = pymupdf.PDF_REDACT_LINE_ART_REMOVE_IF_COVERED
    if pixel_boxes and hasattr(pymupdf, "PDF_REDACT_IMAGE_REMOVE"):
        options["images"] = pymupdf.PDF_REDACT_IMAGE_REMOVE
    else:
        options["images"] = pymupdf.PDF_REDACT_IMAGE_NONE
    try:
        page.apply_redactions(**options)
    except TypeError:
        page.apply_redactions()
    return len(boxes)


def page_image(entry, number=1, width=1200):
    """Лист скана картинкой (только для PDF), без служебных строк сайта."""
    import numpy as np                        # noqa: PLC0415
    import pymupdf                            # noqa: PLC0415

    document = pymupdf.open(path_of(entry))
    try:
        number = min(max(1, number), document.page_count)
        sheet = document[number - 1]
        # Штампы поставщика уже убраны из файлов; если файл пришёл «как есть» —
        # подчищаем на лету, но только когда реклама действительно есть.
        if ARTIFACT_PATTERN.search(sheet.get_text() or ""):
            redact_page_stamps(sheet)
        zoom = width / max(1.0, sheet.rect.width)
        pixmap = sheet.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom))
        picture = np.frombuffer(pixmap.samples, dtype=np.uint8)
        picture = picture.reshape(pixmap.height, pixmap.width, pixmap.n)
        if picture.shape[2] == 4:
            return picture[:, :, :3]
        return picture
    finally:
        document.close()


def first_page(entry, width=280):
    """Маленькая карточка закона — первый лист скана (для PDF)."""
    return page_image(entry, 1, width)


def full_text(entry):
    """Официальный текст закона целиком."""
    path = path_of(entry)
    if not os.path.exists(path):
        return ""
    with open(path, encoding="utf-8", errors="replace") as handle:
        return handle.read()


def text_lines(entry):
    """Текст закона без служебных строк сайта-источника и без повтора названия файла."""
    lines = [line.strip() for line in full_text(entry).splitlines()]
    start = 0
    for index, line in enumerate(lines):
        if line.startswith(("Постановление", "Приказ", "Правила", "Федеральный закон", "152-ФЗ")):
            start = index
            break
    cleaned, previous = [], None
    for line in lines[start:]:
        if line.startswith(("Источник:", "Скачано")) or ARTIFACT_PATTERN.search(line):
            continue
        if line and line == previous:          # подряд идущие повторы убираем
            continue
        cleaned.append(line)
        previous = line
    while cleaned and not cleaned[0].strip():
        cleaned.pop(0)
    return cleaned


def short_name(entry):
    """Короткая подпись для кнопки на карточке."""
    return entry.get("short") or entry["label"][:28]


def search(entry, phrase, limit=400):
    """Поиск слова или фразы по документу.

    Для скана возвращаем номера листов (по одному на лист), для текста — номера строк,
    чтобы можно было открыть это место. Регистр и лишние пробелы не важны, ё = е.
    """
    needle = " ".join((phrase or "").split()).lower().replace("ё", "е")
    if not needle:
        return []
    hits, seen_pages = [], set()
    for position, line in _page_texts(entry):
        flat = " ".join(line.split()).lower().replace("ё", "е")
        if needle not in flat:
            continue
        if entry["kind"] == "pdf":
            if position in seen_pages:
                continue
            seen_pages.add(position)
            hits.append({"position": position, "is_page": True, "snippet": line[:140]})
        else:
            hits.append({"position": position, "is_page": False, "snippet": line[:140]})
        if len(hits) >= limit:
            break
    return hits


def clauses_text(entry, records):
    """Пункты закона, которые есть в базе знаний — для подписи под карточкой."""
    items = [record.get("clause", "") for record in records
             if record.get("document") == entry["label"]]
    return ", ".join(item for item in items if item)


def text_size(entry):
    """Объём официального текста — «сколько читать»."""
    lines = text_lines(entry)
    return {"lines": len(lines), "chars": sum(len(line) for line in lines)}


if __name__ == "__main__":
    import sys                               # noqa: PLC0415

    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:      # noqa: BLE001
        pass
    for item in catalog():
        if item["kind"] == "pdf":
            description = "листов %d" % page_count(item)
        else:
            dimensions = text_size(item)
            description = "текст: %d строк, %d знаков" % (dimensions["lines"],
                                                          dimensions["chars"])
        print("%-44s %-5s %-28s файл %s"
              % (item["label"][:44], item["kind"], description,
                 "есть" if item["exists"] else "НЕТ"))


# Точные названия, переписанные из официальных публикаций (28.11.2026).
# Разбор по первой цитате ошибался: в преамбуле часто упомянут другой акт.
PROFILES.update({
    "pp_290_2013.txt": dict(PROFILES.get("pp_290_2013.txt", {}),
                            title="О минимальном перечне услуг и работ, необходимых для "
                                  "обеспечения надлежащего содержания общего имущества в "
                                  "многоквартирном доме, и порядке их оказания и выполнения"),
    "order_energy_2234_2024.txt": dict(
        PROFILES.get("order_energy_2234_2024.txt", {}),
        title="Об утверждении Правил обеспечения готовности к отопительному периоду и Порядка "
              "проведения оценки обеспечения готовности к отопительному периоду"),
})
