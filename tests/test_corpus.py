# -*- coding: utf-8 -*-
"""Синтетический корпус: состав, разметка, проверка ПДн, детерминизм."""
import hashlib
import json
from pathlib import Path

from tools import check_corpus, make_corpus

ROOT = Path(__file__).resolve().parents[1]
CORPUS = ROOT / "tests" / "corpus"


def manifest():
    return json.loads((CORPUS / "manifest.json").read_text(encoding="utf-8"))


def test_manifest_counts():
    data = manifest()
    assert data["counts"]["pdf_text"] == 10
    assert data["counts"]["scan"] == 8
    assert data["counts"]["photo"] == 6
    assert data["counts"]["qr"] == 3
    assert data["counts"]["incomplete"] == 3
    assert data["counts"]["damaged"] == 2
    assert data["counts"]["wrong_type"] == 2
    assert data["counts"]["total"] == 34


def test_every_document_has_ground_truth():
    data = manifest()
    for item in data["documents"]:
        assert (CORPUS / item["file"]).is_file()
        gt = json.loads((CORPUS / "ground_truth" / (item["doc_id"] + ".json"))
                        .read_text(encoding="utf-8"))
        for key in ("doc_id", "type", "pages", "fields", "codes", "notes"):
            assert key in gt, key
        for field, value in gt["fields"].items():
            assert set(("value", "page", "bbox")) <= set(value), field


def test_check_corpus_passes():
    assert check_corpus.main() == 0


def test_pii_check_catches_phone(tmp_path):
    sample = tmp_path / "phone.txt"
    sample.write_text("телефон 8 999 123-45-67", encoding="utf-8")
    assert check_corpus.find_pii(sample)


def hashes(root):
    return {str(path.relative_to(root)): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in sorted(root.rglob("*")) if path.is_file()}


def test_generator_is_deterministic(tmp_path):
    first, second = tmp_path / "first", tmp_path / "second"
    make_corpus.build(first)
    make_corpus.build(second)
    assert hashes(first) == hashes(second)
