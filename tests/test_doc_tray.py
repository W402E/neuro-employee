"""Строка документов на странице «Документ»: несколько документов, архив, корзина."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import doc_tray  # noqa: E402


def _docs():
    docs = []
    for i in range(3):
        doc_tray.add(docs, "doc%d.pdf" % i, "text %d" % i, "файл",
                     {"type": "акт", "text": "text %d" % i, "fields": []})
    return docs


def test_add_keeps_every_document_and_skips_duplicates():
    docs = _docs()
    assert len(docs) == 3
    again, added = doc_tray.add(docs, "doc1.pdf", "text 1", "файл", {})
    assert added is False
    assert again["id"] == docs[1]["id"]
    assert len(docs) == 3
    assert doc_tray.active_doc(docs, None) is docs[0]


def test_switch_active():
    docs = _docs()
    assert doc_tray.active_doc(docs, docs[2]["id"]) is docs[2]


def test_archive_hide_and_restore():
    docs = _docs()
    doc_tray.to_archive(docs, docs[1]["id"])
    assert doc_tray.counts(docs) == {"active": 2, "archive": 1, "trash": 0}
    assert doc_tray.active_doc(docs, docs[1]["id"]) is docs[0]
    doc_tray.restore(docs, docs[1]["id"])
    assert doc_tray.counts(docs)["active"] == 3
    assert doc_tray.active_doc(docs, docs[1]["id"]) is docs[1]


def test_trash_and_purge():
    docs = _docs()
    doc_tray.to_trash(docs, docs[0]["id"])
    assert doc_tray.counts(docs) == {"active": 2, "archive": 0, "trash": 1}
    assert doc_tray.find_fp(docs, docs[0]["fp"]) is None
    doc_tray.clear_trash(docs)
    assert len(docs) == 2
    doc_tray.purge(docs, docs[1]["id"])
    assert len(docs) == 1


def test_page_document_keeps_two_text_documents():
    from streamlit.testing.v1 import AppTest

    test = AppTest.from_file(str(ROOT / "app.py"), default_timeout=180)
    test.query_params["page"] = "doc"
    test.run()
    assert not test.exception, [str(item) for item in test.exception]
    test.radio[0].set_value("Вставить текст").run()
    test.text_area[0].input("АКТ № 1 проверки вентиляционных каналов\nОбъект: дом 1").run()
    assert not test.exception, [str(item) for item in test.exception]
    assert len(test.session_state["doc_tray"]) == 1
    assert any("＋" in item.label for item in test.button)
    test.text_area[0].input("АКТ № 2 проверки вентиляционных каналов\nОбъект: дом 2").run()
    assert not test.exception, [str(item) for item in test.exception]
    assert len(test.session_state["doc_tray"]) == 2
    labels = [item.label for item in test.button]
    assert any("АКТ № 1" in label for label in labels)
    assert any("＋" in label for label in labels)
    # Переключение на первый документ: активным становится он, а не последний.
    first_id = test.session_state["doc_tray"][0]["id"]
    pick = next(item for item in test.button
                if item.label.startswith("○") and "АКТ № 1" in item.label)
    pick.click().run()
    assert not test.exception, [str(item) for item in test.exception]
    assert test.session_state["doc_active"] == first_id
