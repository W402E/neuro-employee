# -*- coding: utf-8 -*-
"""Конструктор документов: шаблоны, подстановка полей, DOCX/PDF и журнал.

Правило: документ — проект, подписывает человек. Незаполненные поля видны
в интерфейсе и подсвечены в выгрузке; значения в журнал не пишутся.
"""
import hashlib
import html
import io
import json
import re
from datetime import date, datetime
from pathlib import Path

import settings


class DocgenError(Exception):
    """Понятная ошибка конструктора: код, текст, что делать."""

    def __init__(self, code, message, advice=""):
        super().__init__(message)
        self.code = code
        self.message = message
        self.advice = advice

    def user_text(self):
        return self.message + (("\n\nЧто делать: " + self.advice) if self.advice else "")


def default_templates_dir():
    return Path(settings.data_dir()) / "templates"


def default_journal_path():
    return Path(settings.data_dir()) / "journal" / "documents.json"


def _templates_dir(templates_dir):
    return Path(templates_dir) if templates_dir else default_templates_dir()


def _journal_path(journal_path):
    return Path(journal_path) if journal_path else default_journal_path()


def load_templates(templates_dir=None):
    """Все шаблоны из data/templates/*.json по порядку имён."""
    folder = _templates_dir(templates_dir)
    items = []
    if not folder.exists():
        return items
    for path in sorted(folder.glob("*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as problem:
            raise DocgenError("bad_template", "Шаблон %s не читается." % path.name,
                              "Проверьте JSON в data/templates.") from problem
        if isinstance(data, dict) and data.get("id") and data.get("title"):
            items.append(data)
    return items


def load_template(template_id, templates_dir=None):
    """Шаблон по id; понятная ошибка, если его нет."""
    for item in load_templates(templates_dir):
        if item.get("id") == template_id:
            return item
    raise DocgenError("template_not_found", "Шаблон не найден: %s." % template_id,
                      "Проверьте, что файл лежит в data/templates.")


def read_journal(journal_path=None):
    """Журнал созданных документов; нет файла — пустой список."""
    path = _journal_path(journal_path)
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as problem:
        raise DocgenError("bad_journal", "Журнал документов не читается.",
                          "Проверьте data/journal/documents.json.") from problem
    return data if isinstance(data, list) else []


def _write_journal(entries, journal_path=None):
    path = _journal_path(journal_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(entries, ensure_ascii=False, indent=2) + "\n",
                    encoding="utf-8")


def _norm(text):
    return str(text or "").casefold().replace("ё", "е").strip()


def _format_value(value):
    if isinstance(value, float):
        return "{:.2f}".format(value).replace(".", ",")
    return str(value).strip()


def _find_document_value(aliases, document_fields):
    candidates = []
    for item in document_fields or []:
        name = _norm(item.get("field", ""))
        if not name:
            continue
        candidates.append((name, item))
    for alias in aliases or []:
        needle = _norm(alias)
        for name, item in candidates:
            if name == needle and str(item.get("value", "")).strip():
                return item
    for alias in aliases or []:
        needle = _norm(alias)
        for name, item in candidates:
            if needle in name and str(item.get("value", "")).strip():
                return item
    return None


def _document_source(item):
    where = []
    if item.get("page"):
        where.append("стр. %s" % item.get("page"))
    if item.get("line"):
        where.append("строка %s" % item.get("line"))
    rule = str(item.get("how", "")).strip()
    parts = ["документ"]
    if where:
        parts.append(", ".join(where))
    if rule:
        parts.append("правило: " + rule)
    return "; ".join(parts)


def prefill_fields(template, document_fields=(), calculation=None,
                   number="", date_text=""):
    """Поля шаблона: значение, источник и признак заполненности."""
    calculation = calculation or {}
    fields = []
    for spec in template.get("fields", []):
        key = str(spec.get("key", ""))
        label = str(spec.get("label", key))
        value, source, filled = "", "", False
        auto = spec.get("auto")
        if auto == "number":
            value, source, filled = str(number or "").strip(), "автоматически: номер из журнала", bool(number)
        elif auto == "date":
            value, source, filled = str(date_text or "").strip(), "автоматически: дата сборки", bool(date_text)
        elif spec.get("from_calculation"):
            raw = calculation.get(spec["from_calculation"])
            if raw is not None and str(raw).strip() != "":
                value, source, filled = _format_value(raw), "расчёт за месяц", True
            else:
                source = "нет значения в расчёте"
        elif spec.get("from_document"):
            item = _find_document_value(spec["from_document"], document_fields)
            if item is not None:
                value = str(item.get("value", "")).strip()
                source, filled = _document_source(item), True
            else:
                source = "не найдено в разобранном документе"
        else:
            source = "заполняет сотрудник"
        fields.append({"key": key, "label": label, "value": value,
                       "filled": bool(filled), "source": source,
                       "auto": str(auto or "")})
    return fields


def _segments(text, values):
    """Куски текста и места подстановки: (текст, это_незаполненное_поле)."""
    for part in re.split(r"(\{[a-z0-9_]+\})", str(text or "")):
        if part.startswith("{") and part.endswith("}"):
            key = part[1:-1]
            value = values.get(key)
            if value:
                yield str(value), False
            else:
                yield "[не заполнено]", True
        elif part:
            yield part, False


def _render_docx(template, fields):
    from docx import Document
    from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_COLOR_INDEX
    from docx.oxml.ns import qn
    from docx.shared import Pt, RGBColor

    document = Document()
    style = document.styles["Normal"]
    style.font.name = "Times New Roman"
    style.font.size = Pt(12)
    style.element.rPr.rFonts.set(qn("w:eastAsia"), "Times New Roman")
    title = document.add_paragraph()
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    title_run = title.add_run(str(template.get("title", "")))
    title_run.bold = True
    values = {item["key"]: item["value"] for item in fields if item["filled"]}
    for text in template.get("paragraphs", []):
        paragraph = document.add_paragraph()
        for fragment, missing in _segments(text, values):
            run = paragraph.add_run(fragment)
            if missing:
                run.bold = True
                run.font.color.rgb = RGBColor(0xB0, 0, 0)
                run.font.highlight_color = WD_COLOR_INDEX.YELLOW
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def _render_pdf(template, fields):
    import pymupdf

    values = {item["key"]: item["value"] for item in fields if item["filled"]}
    paragraphs = []
    for text in template.get("paragraphs", []):
        pieces = []
        for fragment, missing in _segments(text, values):
            escaped = html.escape(fragment)
            if missing:
                pieces.append('<span class="miss">%s</span>' % escaped)
            else:
                pieces.append(escaped)
        paragraphs.append("<p>%s</p>" % "".join(pieces))
    markup = (
        '<!DOCTYPE html><html lang="ru"><head><meta charset="utf-8">'
        '<style>body{font-family:"Times New Roman",serif;font-size:12pt;line-height:1.4;}'
        'h1{font-size:15pt;text-align:center;}'
        '.miss{color:#b00020;background:#fff2a8;font-weight:bold;}</style></head>'
        '<body><h1>%s</h1>%s</body></html>'
        % (html.escape(str(template.get("title", ""))), "".join(paragraphs))
    )
    history = pymupdf.Story(html=markup)
    buffer = pymupdf.io.BytesIO()
    writer = pymupdf.DocumentWriter(buffer)
    sheet = pymupdf.paper_rect("a4")
    place_2 = sheet + (24, 24, -24, -24)
    more = 1
    while more:
        device = writer.begin_page(sheet)
        more, _ = history.place(place_2)
        history.draw(device)
        writer.end_page()
    writer.close()
    return buffer.getvalue()


def _safe_name(text):
    return re.sub(r"[^\w.-]+", "_", str(text), flags=re.UNICODE).strip("_") or "document"


def _next_number(template, entries, day):
    prefix = str(template.get("number_prefix", "ДОК")).strip() or "ДОК"
    year = day.year
    used = [item for item in entries
            if item.get("template") == template.get("id")
            and str(item.get("date", "")).startswith(str(year))]
    return "%s-%d-%03d" % (prefix, year, len(used) + 1)


def preview(template_id, document_fields=(), calculation=None,
            templates_dir=None, journal_path=None, today=None):
    """Показать поля до сборки; журнал при этом не меняется."""
    template = load_template(template_id, templates_dir)
    day = today or date.today()
    number = _next_number(template, read_journal(journal_path), day)
    fields = prefill_fields(template, document_fields, calculation, number,
                            day.strftime("%d.%m.%Y"))
    return {"template": template, "fields": fields,
            "missing": [item["label"] for item in fields if not item["filled"]],
            "number": number, "date": day.strftime("%d.%m.%Y"),
            "date_iso": day.isoformat()}


def generate(template_id, document_fields=(), calculation=None,
             templates_dir=None, journal_path=None, today=None):
    """Собрать DOCX и PDF, записать номер/дату и журнал созданных документов."""
    template = load_template(template_id, templates_dir)
    day = today or date.today()
    entries = read_journal(journal_path)
    number = _next_number(template, entries, day)
    date_text = day.strftime("%d.%m.%Y")
    fields = prefill_fields(template, document_fields, calculation, number, date_text)
    missing = [item["label"] for item in fields if not item["filled"]]
    try:
        docx_bytes = _render_docx(template, fields)
        pdf_bytes = _render_pdf(template, fields)
    except Exception as problem:      # noqa: BLE001
        raise DocgenError("render_failed", "Не удалось собрать документ.",
                          "Проверьте установку python-docx и pymupdf.") from problem
    docx_name = "%s.docx" % _safe_name(number)
    pdf_name = "%s.pdf" % _safe_name(number)
    if docx_bytes[:2] != b"PK" or pdf_bytes[:4] != b"%PDF":
        raise DocgenError("render_failed", "Документ собрался не полностью.",
                          "Попробуйте ещё раз; если повторится — проверьте пакеты.")
    entry = {
        "id": "%s-%s" % (template_id, _safe_name(number)),
        "template": template_id,
        "title": template.get("title", ""),
        "number": number,
        "date": day.isoformat(),
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "source": template.get("source", ""),
        "formats": ["docx", "pdf"],
        "files": {"docx": docx_name, "pdf": pdf_name},
        "sha256": {"docx": hashlib.sha256(docx_bytes).hexdigest(),
                   "pdf": hashlib.sha256(pdf_bytes).hexdigest()},
        "fields": [{"key": item["key"], "label": item["label"],
                    "filled": item["filled"], "source": item["source"]}
                   for item in fields],
    }
    entries.append(entry)
    _write_journal(entries, journal_path)
    return {"template": template, "fields": fields, "missing": missing,
            "number": number, "date": date_text, "date_iso": day.isoformat(),
            "docx_bytes": docx_bytes, "pdf_bytes": pdf_bytes,
            "docx_name": docx_name, "pdf_name": pdf_name, "journal": entry}
