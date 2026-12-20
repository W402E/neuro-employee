# -*- coding: utf-8 -*-
"""Проверки пульта воеводы — tools/dashboard.py (20.12.2026)."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for folder in (ROOT, ROOT / "tools"):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))

import dashboard  # noqa: E402


def _fake_state():
    return {
        "at": "20.12.2026 17:00:00",
        "dsh": {"ok": True, "name": "DSH (оркестратор)", "used": 583681,
                "limit": 1048576, "percent": 56, "remaining": 464895,
                "running": False, "title": "Приветствие", "model": "deepseek-flash",
                "state_text": "ждёт"},
        "multitool": {"ok": True, "name": "MultiTool (воевода)", "used": 254483,
                      "limit": 1000000, "percent": 25, "remaining": 745517,
                      "model": "deepseek-flash"},
        "ollama": {"ok": True, "loaded": [], "models": ["qwen2.5:3b"]},
        "app": {"ok": True, "text": "ok"},
        "git": {"ok": True, "branch": "diploma/hardening", "head": "e8d3d23 тест",
                "dirty": False, "same_branches": True, "log": ["e8d3d23 тест"]},
        "watcher": {"ok": True, "count": 1},
        "stages": [{"number": "7.1", "name": "Tesseract", "status": "выполнено",
                    "kind": "done"},
                   {"number": "7.6", "name": "Адвокат квитанции", "status": "открыто",
                    "kind": "open"}],
        "decisions": [["20.12.2026", "решение", "причина"]],
        "last_check": {"name": "final-vision-2026-12-20-checkall.txt",
                       "time": "20.12.2026 16:54"},
    }


def test_pct():
    assert dashboard._pct(250_000, 1_000_000) == 25
    assert dashboard._pct(0, 1_000_000) == 0
    assert dashboard._pct(5, 0) is None


def test_stages_parsed():
    stages = {s["number"]: s for s in dashboard.read_stages()}
    assert stages["7.1"]["kind"] == "done"
    assert "7.6" in stages
    for stage in stages.values():
        assert stage["kind"] in ("done", "partial", "open")


def test_render_has_context_windows_and_no_token():
    import re

    text = dashboard.render(_fake_state())
    assert "Окна контекста" in text
    assert "Сжать (MultiTool)" in text and "Компакт (DSH)" in text
    assert "56%" in text and "25%" in text
    assert "token=" not in text.lower()
    urls = re.findall(r"https?://[^\s\"'<>]+", text)
    allowed = ("http://127.0.0.1", "https://github.com/W402E/neuro-employee")
    assert urls and all(url.startswith(allowed) for url in urls)
    assert 'onclick="runAction(\'multitool\')"' in text
    assert 'onclick="runAction(\'dsh\')"' in text
