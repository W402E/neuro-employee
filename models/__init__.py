# -*- coding: utf-8 -*-
"""Типы данных продукта: документ, поле, проверка, вердикт.

Здесь только данные и правила их представления; Streamlit и чтение файлов
в модели не входят.
"""
from dataclasses import dataclass, field


@dataclass
class DocumentField:
    name: str
    value: str
    page: int | None = None
    line: int | None = None
    kind: str = ""
    how: str = ""
    label: str = ""


@dataclass
class CodeCheck:
    code: str
    value: str
    verdict: str
    valid: bool | None = None
    how: str = ""
    meaning: str = ""


@dataclass
class Verdict:
    status: str
    message: str = ""
    missing: list[str] = field(default_factory=list)


@dataclass
class Document:
    name: str
    doc_type: str
    pages: int
    fields: list[DocumentField] = field(default_factory=list)
    codes: list[CodeCheck] = field(default_factory=list)
    verdict: Verdict | None = None
    trace: list[dict] = field(default_factory=list)
