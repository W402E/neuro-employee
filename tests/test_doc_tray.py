"""Строка загрузки страницы «Документ»: несколько документов, выбор, удаление."""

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


def test_delete_switches_to_next_or_prev():
    docs = _docs()
    ids = [doc["id"] for doc in docs]
    assert doc_tray.delete(docs, ids[0], ids[0]) == ids[1]
    assert [doc["id"] for doc in docs] == [ids[1], ids[2]]
    assert doc_tray.delete(docs, ids[2], ids[2]) == ids[1]
    assert doc_tray.delete(docs, ids[1], ids[1]) is None
    assert docs == []


def test_page_document_keeps_two_documents_and_events():
    from streamlit.testing.v1 import AppTest

    test = AppTest.from_file(str(ROOT / "app.py"), default_timeout=180)
    test.query_params["page"] = "doc"
    test.run()
    assert not test.exception, [str(item) for item in test.exception]
    test.radio[0].set_value("Вставить текст").run()
    test.text_area[0].input("АКТ № 1 проверки вентиляционных каналов\nОбъект: дом 1").run()
    assert not test.exception, [str(item) for item in test.exception]
    assert len(test.session_state["doc_tray"]) == 1
    test.text_area[0].input("АКТ № 2 проверки вентиляционных каналов\nОбъект: дом 2").run()
    assert not test.exception, [str(item) for item in test.exception]
    assert len(test.session_state["doc_tray"]) == 2
    ids = [doc["id"] for doc in test.session_state["doc_tray"]]

    # Стрелки ← и → переключают документы по кругу.
    assert any(item.label == "→" for item in test.button)
    next(item for item in test.button if item.label == "→").click().run()
    assert test.session_state["doc_active"] == ids[0]
    next(item for item in test.button if item.label == "←").click().run()
    assert test.session_state["doc_active"] == ids[1]

    # Переходим на «Файл» — строка загрузки (компонент) активна.
    test.radio[0].set_value("Файл").run()
    assert not test.exception, [str(item) for item in test.exception]
    ids = [doc["id"] for doc in test.session_state["doc_tray"]]

    # Клик по первому чипу — событие select.
    test.session_state["doc_strip"] = {"seq": 501, "action": "select", "id": ids[0]}
    test.run()
    assert test.session_state["doc_active"] == ids[0]

    # Удаление активного (первого) — активным становится следующий.
    test.session_state["doc_strip"] = {"seq": 502, "action": "delete", "id": ids[0]}
    test.run()
    assert [doc["id"] for doc in test.session_state["doc_tray"]] == [ids[1]]
    assert test.session_state["doc_active"] == ids[1]

    # Удаление последнего — список пуст, активного нет.
    test.session_state["doc_strip"] = {"seq": 503, "action": "delete", "id": ids[1]}
    test.run()
    assert test.session_state["doc_tray"] == []
    assert not test.session_state.get("doc_active")
