"""Список документов страницы «Документ»: в работе, архив, корзина.

Чистые функции без Streamlit — проверяются тестами. Записи — обычные словари:
id, name, source, fp, result, image, needs_ocr, status.
"""

from __future__ import annotations

import hashlib

ACTIVE = "active"
ARCHIVE = "archive"
TRASH = "trash"


def fingerprint(name: str, text: str) -> str:
    """Отпечаток документа: имя + текст. Повторно один документ не добавляется."""
    raw = (str(name) + "\0" + str(text or "")).encode("utf-8")
    return hashlib.sha1(raw).hexdigest()[:16]


def find_fp(docs: list[dict], fp: str) -> dict | None:
    """Документ с тем же отпечатком, кроме лежащего в корзине."""
    for doc in docs:
        if doc.get("fp") == fp and doc.get("status") != TRASH:
            return doc
    return None


def _unique_id(docs: list[dict], base: str) -> str:
    taken = {doc.get("id") for doc in docs}
    doc_id = base
    counter = 2
    while doc_id in taken:
        doc_id = "%s-%d" % (base, counter)
        counter += 1
    return doc_id


def add(docs: list[dict], name: str, text: str, source: str, result: dict,
        image=None, needs_ocr: bool = False) -> tuple[dict, bool]:
    """Добавить документ в список или вернуть уже существующий (без дублей)."""
    fp = fingerprint(name, text)
    existing = find_fp(docs, fp)
    if existing is not None:
        if existing.get("status") == ARCHIVE:
            existing["status"] = ACTIVE
        return existing, False
    doc = {
        "id": _unique_id(docs, "d" + fp[:8]),
        "name": name,
        "source": source,
        "fp": fp,
        "result": result,
        "image": image,
        "needs_ocr": bool(needs_ocr),
        "status": ACTIVE,
    }
    docs.append(doc)
    return doc, True


def find(docs: list[dict], doc_id: str) -> dict | None:
    for doc in docs:
        if doc.get("id") == doc_id:
            return doc
    return None


def active_doc(docs: list[dict], active_id: str | None = None) -> dict | None:
    """Выбранный документ, если он в работе; иначе первый из тех, что в работе."""
    if active_id:
        chosen = find(docs, active_id)
        if chosen is not None and chosen.get("status") == ACTIVE:
            return chosen
    for doc in docs:
        if doc.get("status") == ACTIVE:
            return doc
    return None


def set_status(docs: list[dict], doc_id: str, status: str) -> bool:
    doc = find(docs, doc_id)
    if doc is None:
        return False
    doc["status"] = status
    return True


def to_archive(docs: list[dict], doc_id: str) -> bool:
    return set_status(docs, doc_id, ARCHIVE)


def restore(docs: list[dict], doc_id: str) -> bool:
    return set_status(docs, doc_id, ACTIVE)


def to_trash(docs: list[dict], doc_id: str) -> bool:
    return set_status(docs, doc_id, TRASH)


def purge(docs: list[dict], doc_id: str) -> bool:
    doc = find(docs, doc_id)
    if doc is None:
        return False
    docs.remove(doc)
    return True


def delete(docs: list[dict], doc_id: str, active_id: str | None = None) -> str | None:
    """Удалить документ из списка; вернуть id нового активного (следующий/предыдущий или None)."""
    working = [doc for doc in docs if doc.get("status") == ACTIVE]
    ids = [doc.get("id") for doc in working]
    if doc_id not in ids:
        purge(docs, doc_id)
        if active_id in [doc.get("id") for doc in docs if doc.get("status") == ACTIVE]:
            return active_id
        rest = [doc.get("id") for doc in docs if doc.get("status") == ACTIVE]
        return rest[0] if rest else None
    idx = ids.index(doc_id)
    purge(docs, doc_id)
    rest = [doc.get("id") for doc in docs if doc.get("status") == ACTIVE]
    if active_id != doc_id and active_id in rest:
        return active_id
    if not rest:
        return None
    return rest[idx] if idx < len(rest) else rest[-1]


def clear_trash(docs: list[dict]) -> int:
    before = len(docs)
    docs[:] = [doc for doc in docs if doc.get("status") != TRASH]
    return before - len(docs)


def counts(docs: list[dict]) -> dict[str, int]:
    return {
        ACTIVE: sum(1 for doc in docs if doc.get("status") == ACTIVE),
        ARCHIVE: sum(1 for doc in docs if doc.get("status") == ARCHIVE),
        TRASH: sum(1 for doc in docs if doc.get("status") == TRASH),
    }
