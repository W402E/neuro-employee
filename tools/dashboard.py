# -*- coding: utf-8 -*-
"""Пульт воеводы — внутренний HTML-щиток состояния проекта и контекстов (20.12.2026).

Собирает в один файл `docs/dashboard.html`:
    * лампочки: DSH (работает/ждёт), сторож журнала, Ollama, приложение, git;
    * окна контекста: MultiTool (из базы сессий) и DSH (через локальный API);
    * этапы этапа 7 из `docs/requirements-map.md` и последние решения из decision-log;
    * подсказку по командам MultiTool (слэш-меню).

Запуск:
    .venv\\Scripts\\python.exe tools\\dashboard.py            (обновление каждые 30 с)
    .venv\\Scripts\\python.exe tools\\dashboard.py --once     (один раз)
    .venv\\Scripts\\python.exe tools\\dashboard.py --interval 15

Секреты (токен DSH) в файл НЕ пишутся: ссылка на DSH идёт без токена.
"""
from __future__ import annotations

import argparse
import base64
import ctypes
import ctypes.wintypes as wt
import datetime as dt
import html
import http.cookiejar
import http.server
import json
import os
import pathlib
import re
import sqlite3
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[1]
DASHBOARD = ROOT / "docs" / "dashboard.html"
DASHBOARD_HOST = "127.0.0.1"
DASHBOARD_PORT = 8502
MULTITOOL_LOCK = pathlib.Path(
    r"C:\Users\w4000\AppData\Roaming\ai.gigatool.desktop\instance.lock.json")
_CACHE = {"html": "", "state": None, "at": ""}
DECISION_LOG = ROOT / "docs" / "decision-log.md"
REQS_MAP = ROOT / "docs" / "requirements-map.md"
EVIDENCE_DIR = ROOT / "docs" / "evidence"

MULTITOOL_DB = pathlib.Path(r"C:\Users\w4000\.local\share\gigatool\opencode.db")
MULTITOOL_LIMIT = 1_000_000
DSH_TOKEN_LOG = pathlib.Path(
    r"C:\Users\w4000\AppData\Local\Temp\dsh_web_restart_out.log")
DSH_BASE = "http://127.0.0.1:3080"
OLLAMA_BASE = "http://127.0.0.1:11434"
APP_HEALTH = "http://127.0.0.1:8501/_stcore/health"

SH_COMPACT = 60
SH_HIGH = 80

MULTITOOL_COMMANDS = [
    ("Сжать сессию", "сократить контекст — кнопка «Сжать» в окне «Контекст»"),
    ("Новая сессия", "начать новый чат"),
    ("Создать ответвление", "новая сессия из сообщения"),
    ("Вопрос на полях", "спросить, не добавляя в историю чата"),
    ("Отменить / Повторить", "отменить или повторить сообщение"),
    ("Архив чатов", "архивные сессии"),
    ("Выбрать модель", "сменить модель"),
    ("Следующий уровень рассуждений", "вариант reasoning"),
    ("Палитра команд", "все команды одним списком"),
    ("Открыть настройки", "настройки приложения"),
    ("Открыть журнал", "лог и ошибки"),
    ("Использование и лимиты", "токены и квота"),
    ("Открыть справку / Что нового", "помощь и обновления"),
    ("Скрыть или показать сайдбар", "боковая панель"),
    ("Переключить рабочие пространства", "рабочие пространства"),
    ("Новый терминал / Переключить терминал", "терминал"),
    ("Цикл тем / Языков", "оформление и язык"),
    ("Записать встречу / Завершить запись", "встречи"),
    ("Поделиться сессией", "публичная ссылка (только по слову)"),
    ("Автоматически разрешать / Остановить", "режим разрешений"),
    ("Цикл агентов", "переключение агента"),
    ("Открыть файл / Проект", "файл и проект"),
    ("Фокус на поле ввода", "ввод"),
]


def _now_text():
    return dt.datetime.now().strftime("%d.%m.%Y %H:%M:%S")


def _pct(used, limit):
    if used is None or not limit:
        return None
    return min(100, round(used * 100.0 / limit))


def _num(value):
    return f"{int(round(value)):,}".replace(",", " ")


def _http_json(url, timeout=4, opener=None):
    req = urllib.request.Request(url, headers={"Accept": "application/json"})
    fetch = opener.open if opener is not None else urllib.request.urlopen
    with fetch(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8", "replace"))


def read_multitool_context():
    """Контекст MultiTool: последнее сообщение ассистента в последней сессии."""
    result = {"ok": False, "name": "MultiTool (воевода)", "error": ""}
    try:
        con = sqlite3.connect(
            "file:%s?mode=ro" % MULTITOOL_DB.as_posix(), uri=True, timeout=3)
        try:
            row = con.execute(
                "select id, title, directory, time_updated from session "
                "order by time_updated desc limit 1").fetchone()
            if not row:
                result["error"] = "сессии не найдены"
                return result
            sid, title, directory, updated = row
            used = None
            model = ""
            provider = ""
            msg_time = 0
            rows = con.execute(
                "select data, time_created from message where session_id = ? "
                "order by time_created desc limit 40", (sid,)).fetchall()
            for data, created in rows:
                try:
                    payload = json.loads(data)
                except Exception:      # noqa: BLE001
                    continue
                tokens = payload.get("tokens") or {}
                total = tokens.get("total")
                if isinstance(total, (int, float)) and total > 0:
                    used = int(total)
                    model = payload.get("modelID") or model
                    provider = payload.get("providerID") or provider
                    msg_time = created or 0
                    break
            result.update({
                "ok": used is not None,
                "session": sid,
                "title": title or "",
                "directory": directory or "",
                "used": used or 0,
                "limit": MULTITOOL_LIMIT,
                "percent": _pct(used or 0, MULTITOOL_LIMIT),
                "remaining": max(0, MULTITOOL_LIMIT - int(used or 0)),
                "model": model,
                "provider": provider,
                "msg_time": msg_time,
            })
        finally:
            con.close()
    except Exception as exc:      # noqa: BLE001
        result["error"] = str(exc)
    return result


def _dsh_token():
    try:
        text = DSH_TOKEN_LOG.read_text(encoding="utf-8", errors="replace")
    except Exception:      # noqa: BLE001
        return ""
    found = re.findall(r"[?&]token=([A-Za-z0-9_-]+)", text)
    return found[-1] if found else ""


def _dsh_rpc(opener, method, args, timeout=5):
    body = json.dumps({
        "type": "client-request",
        "rpcId": "dash-" + method.replace("/", "-"),
        "method": method,
        "payload": {"args": args},
    }).encode("utf-8")
    req = urllib.request.Request(
        DSH_BASE + "/api/" + method, data=body,
        headers={"Content-Type": "application/json"})
    with opener.open(req, timeout=timeout) as resp:
        payload = json.loads(resp.read().decode("utf-8", "replace"))
    result = payload.get("result") or {}
    if not result.get("ok"):
        raise RuntimeError(str(result.get("error"))[:200])
    return result.get("value") or {}


def read_dsh_state():
    """DSH: сессия, контекст (contextPressure), модель, цель."""
    result = {"ok": False, "name": "DSH (оркестратор)", "error": ""}
    token = _dsh_token()
    if not token:
        result["error"] = "токен не найден в логе перезапуска DSH"
        return result
    try:
        jar = http.cookiejar.CookieJar()
        opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(jar))
        opener.open(DSH_BASE + "/?token=" + token, timeout=4).read()
        listing = _dsh_rpc(opener, "session/list", {"_request": {}})
        items = listing.get("items") or []
        if not items:
            result["error"] = "сессий DSH нет"
            return result
        item = max(items, key=lambda it: it.get("updatedAt") or 0)
        sid = item.get("sessionId")
        proj = _dsh_rpc(opener, "session/projections",
                        {"request": {"sessionId": sid}})
        values = (proj.get("values") or {})
        pressure = values.get("contextPressure") or {}
        breakdown = values.get("contextBreakdown") or {}
        model_sel = values.get("modelSelection") or {}
        last_model = (model_sel.get("lastUsed") or {})
        goal = ((values.get("goal") or {}).get("goal") or {})
        questions = (values.get("userQuestions") or {}).get("active") or []
        used = pressure.get("projectedTokens")
        if used is None:
            used = pressure.get("pressureTokens")
        limit = pressure.get("contextWindow")
        result.update({
            "ok": bool(limit),
            "session": sid,
            "title": values.get("title") or "",
            "running": bool(item.get("running")),
            "used": int(used or 0),
            "limit": int(limit or 0),
            "percent": _pct(used or 0, limit or 0),
            "remaining": max(0, int(limit or 0) - int(used or 0)),
            "model": last_model.get("model") or "",
            "provider": last_model.get("provider") or "",
            "system": breakdown.get("systemTokens"),
            "tools": breakdown.get("toolsTokens"),
            "messages": breakdown.get("messageTokens"),
            "goal": goal.get("objective") or "",
            "goal_phase": goal.get("phase") or "",
            "questions": len(questions),
            "updated": item.get("updatedAt") or 0,
        })
    except Exception as exc:      # noqa: BLE001
        result["error"] = str(exc)
    return result


def _process_env(pid):
    """Переменные окружения другого процесса (только чтение, Windows)."""
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    ntdll = ctypes.WinDLL("ntdll")
    k32.OpenProcess.restype = wt.HANDLE
    k32.OpenProcess.argtypes = [wt.DWORD, wt.BOOL, wt.DWORD]
    k32.ReadProcessMemory.argtypes = [wt.HANDLE, ctypes.c_void_p,
                                      ctypes.c_void_p, ctypes.c_size_t,
                                      ctypes.POINTER(ctypes.c_size_t)]
    k32.ReadProcessMemory.restype = wt.BOOL
    k32.CloseHandle.argtypes = [wt.HANDLE]
    handle = k32.OpenProcess(0x0400 | 0x0010, False, int(pid))
    if not handle:
        raise RuntimeError("OpenProcess не удался")
    try:
        class PBI(ctypes.Structure):
            _fields_ = [("ExitStatus", ctypes.c_long), ("Pad", ctypes.c_int),
                        ("PebBaseAddress", ctypes.c_void_p),
                        ("AffinityMask", ctypes.c_void_p),
                        ("BasePriority", ctypes.c_long),
                        ("UniqueProcessId", ctypes.c_void_p),
                        ("InheritedFromUniqueProcessId", ctypes.c_void_p)]

        pbi = PBI()
        ret = ctypes.c_ulong(0)
        ntdll.NtQueryInformationProcess(handle, 0, ctypes.byref(pbi),
                                        ctypes.sizeof(pbi), ctypes.byref(ret))
        got = ctypes.c_size_t(0)

        def read(addr, size):
            buf = ctypes.create_string_buffer(size)
            ok = k32.ReadProcessMemory(handle, ctypes.c_void_p(addr), buf, size,
                                       ctypes.byref(got))
            return buf.raw if ok and got.value == size else None

        raw = read(pbi.PebBaseAddress, 0x40)
        params = int.from_bytes(raw[0x20:0x28], "little")
        pp = read(params, 0x200)
        ptr = int.from_bytes(pp[0x80:0x88], "little")
        block = read(ptr, 60000) or b""
        text = block.decode("utf-16-le", "replace")
        out = {}
        for line in text.split("\x00"):
            if "=" in line:
                key, _, value = line.partition("=")
                out[key] = value
        return out
    finally:
        k32.CloseHandle(handle)


def _multitool_sidecar():
    """Порт и учётные данные sidecar MultiTool (из окружения его процесса)."""
    lock = json.loads(MULTITOOL_LOCK.read_text(encoding="utf-8"))
    pid = int(lock.get("pid") or 0)
    if not pid:
        raise RuntimeError("PID MultiTool не найден в instance.lock.json")
    env = _process_env(pid)
    user = env.get("OPENCODE_SERVER_USERNAME", "opencode")
    password = env.get("OPENCODE_SERVER_PASSWORD", "")
    if not password:
        raise RuntimeError("OPENCODE_SERVER_PASSWORD не найден")
    ports = []
    out = _run(["powershell", "-NoProfile", "-Command",
                "Get-NetTCPConnection -State Listen -OwningProcess %d | "
                "Select-Object -ExpandProperty LocalPort" % pid], timeout=8)
    ports = [int(x) for x in out.split() if x.strip().isdigit()]
    auth = base64.b64encode(("%s:%s" % (user, password)).encode()).decode()
    for port in ports:
        try:
            req = urllib.request.Request(
                "http://127.0.0.1:%d/global/health" % port,
                headers={"Authorization": "Basic " + auth})
            with urllib.request.urlopen(req, timeout=3) as resp:
                data = json.loads(resp.read().decode("utf-8", "replace"))
                if data.get("healthy"):
                    return port, auth
        except Exception:      # noqa: BLE001
            continue
    raise RuntimeError("живой sidecar MultiTool не найден")


def compact_multitool():
    """«Сжать» MultiTool: POST /session/{id}/summarize в его sidecar."""
    try:
        ctx = read_multitool_context()
        sid = ctx.get("session") or ""
        provider = ctx.get("provider") or ""
        model = ctx.get("model") or ""
        if not sid:
            return {"ok": False, "message": "Активная сессия MultiTool не найдена"}
        port, auth = _multitool_sidecar()
        body = json.dumps({"providerID": provider, "modelID": model,
                           "auto": False}).encode("utf-8")
        req = urllib.request.Request(
            "http://127.0.0.1:%d/session/%s/summarize" % (port, sid),
            data=body, method="POST",
            headers={"Authorization": "Basic " + auth,
                     "Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=20) as resp:
            resp.read()
        return {"ok": True,
                "message": "Сжатие MultiTool запущено. Через 1–2 минуты контекст уменьшится."}
    except Exception as exc:      # noqa: BLE001
        return {"ok": False, "message": "Не удалось сжать MultiTool: %s" % str(exc)[:200]}


def compact_dsh():
    """«Компакт» DSH: команда /compact через локальный API DSH."""
    try:
        token = _dsh_token()
        if not token:
            return {"ok": False, "message": "Токен DSH не найден"}
        jar = http.cookiejar.CookieJar()
        opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(jar))
        opener.open(DSH_BASE + "/?token=" + token, timeout=4).read()
        listing = _dsh_rpc(opener, "session/list", {"_request": {}})
        items = listing.get("items") or []
        if not items:
            return {"ok": False, "message": "Сессий DSH нет"}
        item = max(items, key=lambda it: it.get("updatedAt") or 0)
        if item.get("running"):
            return {"ok": False,
                    "message": "DSH сейчас работает — «Компакт» после конца турна"}
        body = json.dumps({
            "type": "client-request",
            "rpcId": "dash-compact",
            "method": "commands/execute",
            "payload": {"args": {"agentId": item.get("sessionId"),
                                 "line": "/compact",
                                 "submittedAttachments": []}},
        }).encode("utf-8")
        req = urllib.request.Request(DSH_BASE + "/api/commands/execute",
                                     data=body,
                                     headers={"Content-Type": "application/json"})
        with opener.open(req, timeout=15) as resp:
            payload = json.loads(resp.read().decode("utf-8", "replace"))
        result = payload.get("result") or {}
        if not result.get("ok"):
            raise RuntimeError(str(result.get("error"))[:200])
        return {"ok": True,
                "message": "Команда /compact отправлена в DSH. Контекст уменьшится "
                           "через полминуты-минуту."}
    except Exception as exc:      # noqa: BLE001
        return {"ok": False, "message": "Не удалось сжать DSH: %s" % str(exc)[:200]}


def read_ollama():
    result = {"ok": False, "loaded": [], "models": [], "error": ""}
    try:
        ps = _http_json(OLLAMA_BASE + "/api/ps", timeout=3)
        result["loaded"] = [
            {"name": m.get("name", ""),
             "size": m.get("size") or 0,
             "vram": m.get("size_vram") or 0,
             "expires": m.get("expires_at") or ""}
            for m in (ps.get("models") or [])]
    except Exception as exc:      # noqa: BLE001
        result["error"] = "ollama: " + str(exc)[:120]
    try:
        tags = _http_json(OLLAMA_BASE + "/api/tags", timeout=3)
        result["models"] = [m.get("name", "") for m in (tags.get("models") or [])]
        result["ok"] = True
    except Exception:      # noqa: BLE001
        pass
    return result


def read_app_health():
    try:
        text = urllib.request.urlopen(APP_HEALTH, timeout=3).read().decode(
            "utf-8", "replace").strip()
        return {"ok": text.lower() == "ok", "text": text}
    except Exception as exc:      # noqa: BLE001
        return {"ok": False, "text": str(exc)[:120]}


def _run(cmd, timeout=10):
    try:
        out = subprocess.run(cmd, capture_output=True, timeout=timeout)
        return (out.stdout or b"").decode("utf-8", "replace")
    except Exception:      # noqa: BLE001
        return ""


def read_git():
    result = {"ok": False}
    try:
        branch = _run(["git", "-C", str(ROOT), "rev-parse", "--abbrev-ref", "HEAD"]).strip()
        head = _run(["git", "-C", str(ROOT), "log", "-1", "--format=%h %s"]).strip()
        status = _run(["git", "-C", str(ROOT), "status", "--porcelain"]).strip()
        ab = _run(["git", "-C", str(ROOT), "rev-list", "--left-right", "--count",
                   "main...diploma/hardening"]).strip().split()
        same = ab == ["0", "0"] if len(ab) == 2 else None
        log = _run(["git", "-C", str(ROOT), "log", "--oneline", "-5"]).strip().splitlines()
        result.update({
            "ok": bool(branch and head),
            "branch": branch,
            "head": head,
            "dirty": bool(status),
            "same_branches": same,
            "log": log,
        })
    except Exception as exc:      # noqa: BLE001
        result["error"] = str(exc)
    return result


def read_watcher():
    """Есть ли живой сторож watch_dsh_q.mjs (считаем процессы node с этим словом)."""
    try:
        cmd = ("Get-CimInstance Win32_Process -Filter \"Name='node.exe'\" | "
               "Where-Object { $_.CommandLine -match 'watch_dsh_q' } | "
               "Measure-Object | Select-Object -ExpandProperty Count")
        out = _run(["powershell", "-NoProfile", "-Command", cmd], timeout=8).strip()
        return {"ok": True, "count": int(out or "0")}
    except Exception as exc:      # noqa: BLE001
        return {"ok": False, "count": 0, "error": str(exc)[:120]}


def read_stages():
    """Строки таблицы 7.x из requirements-map.md."""
    stages = []
    try:
        text = REQS_MAP.read_text(encoding="utf-8", errors="replace")
        for line in text.splitlines():
            m = re.match(r"^\|\s*(7\.\d+)\s*\|\s*(.+?)\s*\|\s*(.+?)\s*\|\s*(.+?)\s*\|\s*$", line)
            if not m:
                continue
            number, name, _what, status = m.groups()
            plain = status.replace("**", "")
            if plain.startswith("выполнено"):
                kind = "done"
            elif "частично" in plain:
                kind = "partial"
            else:
                kind = "open"
            stages.append({
                "number": number,
                "name": name.replace("`", ""),
                "status": plain[:260],
                "kind": kind,
            })
    except Exception as exc:      # noqa: BLE001
        stages.append({"number": "!", "name": "ошибка чтения",
                       "status": str(exc)[:160], "kind": "open"})
    return stages


def read_decisions(limit=6):
    rows = []
    try:
        text = DECISION_LOG.read_text(encoding="utf-8", errors="replace")
        for line in text.splitlines():
            m = re.match(r"^\|\s*(\d{2}\.\d{2}\.\d{4})\s*\|\s*(.+?)\s*\|\s*(.+?)\s*\|\s*(.+?)\s*\|\s*$", line)
            if m:
                rows.append([cell.strip() for cell in m.groups()])
    except Exception:      # noqa: BLE001
        pass
    return rows[-limit:]


def read_last_check():
    try:
        files = sorted(EVIDENCE_DIR.glob("*checkall*"), key=lambda p: p.stat().st_mtime)
        if not files:
            return None
        last = files[-1]
        return {"name": last.name,
                "time": dt.datetime.fromtimestamp(last.stat().st_mtime).strftime("%d.%m.%Y %H:%M")}
    except Exception:      # noqa: BLE001
        return None


def collect_state():
    return {
        "at": _now_text(),
        "dsh": read_dsh_state(),
        "multitool": read_multitool_context(),
        "ollama": read_ollama(),
        "app": read_app_health(),
        "git": read_git(),
        "watcher": read_watcher(),
        "stages": read_stages(),
        "decisions": read_decisions(),
        "last_check": read_last_check(),
    }


def _esc(value):
    return html.escape(str(value if value is not None else ""))


def _lamp(on, on_text, off_text, tone="ok"):
    css = "lamp " + ("on " + tone if on else "off")
    return '<span class="%s"><span class="dot"></span>%s</span>' % (
        css, _esc(on_text if on else off_text))


def _context_card(data, action, button_name, button_hint, note=""):
    button = (
        '<div class="btnrow"><button class="act" id="btn-%s" '
        'onclick="runAction(\'%s\')">%s</button>'
        '<span class="muted">%s</span></div>'
        '<div class="result" id="result-%s"></div>'
        % (action, action, _esc(button_name), _esc(button_hint), action))
    if not data.get("ok"):
        return (
            '<div class="card ctx bad"><h3>%s</h3>'
            '<div class="big">нет данных</div><div class="muted">%s</div>%s</div>'
            % (_esc(data.get("name", "")), _esc(data.get("error") or "недоступно"),
               button))
    pct = data.get("percent") or 0
    tone = "high" if pct >= SH_HIGH else ("warn" if pct >= SH_COMPACT else "good")
    extra = []
    if data.get("model"):
        extra.append("модель: %s" % data["model"])
    if data.get("system") is not None:
        extra.append("система %s · инструменты %s · сообщения %s" % (
            _num(data.get("system") or 0), _num(data.get("tools") or 0),
            _num(data.get("messages") or 0)))
    if data.get("state_text"):
        extra.append(data["state_text"])
    return (
        '<div class="card ctx %s">'
        '<h3>%s</h3>'
        '<div class="pctrow"><span class="big">%d%%</span>'
        '<span class="of">%s из %s · запас %s</span></div>'
        '<div class="bar"><span style="width:%d%%"></span></div>'
        '<div class="muted">%s</div>'
        '%s'
        '%s</div>'
        % (tone, _esc(data.get("name", "")), pct, _num(data.get("used") or 0),
           _num(data.get("limit") or 0), _num(data.get("remaining") or 0),
           max(0, min(100, pct)), _esc(" · ".join(extra)), button,
           ('<div class="note">%s</div>' % _esc(note)) if note else "")
    )


def render(state):
    dsh = state["dsh"]
    mt = state["multitool"]
    ollama = state["ollama"]
    app = state["app"]
    git = state["git"]
    watcher = state["watcher"]

    lamps = []
    lamps.append(
        '<div class="cell"><div class="cap">DSH (оркестратор)</div>%s'
        '<div class="muted">%s</div></div>'
        % (_lamp(dsh.get("running"), "РАБОТАЕТ — идёт турн", "ЖДЁТ задание",
                 tone="busy"),
           _esc("сессия «%s» · %s" % (dsh.get("title", ""), dsh.get("model", "")) if dsh.get("ok") else dsh.get("error", ""))))
    lamps.append(
        '<div class="cell"><div class="cap">Сторож журнала</div>%s'
        '<div class="muted">watch_dsh_q.mjs — сообщит о конце турна</div></div>'
        % _lamp(watcher.get("count", 0) > 0,
                "запущен (%d)" % watcher.get("count", 0), "не запущен"))
    if ollama.get("loaded"):
        names = ", ".join(m["name"] for m in ollama["loaded"])
    else:
        names = "загруженной модели нет"
    lamps.append(
        '<div class="cell"><div class="cap">Ollama (локальные модели)</div>%s'
        '<div class="muted">%s · всего моделей: %d</div></div>'
        % (_lamp(bool(ollama.get("loaded")), "загружено: " + names,
                 names + (" (Ollama не отвечает)" if not ollama.get("ok") else "")),
           _esc(", ".join(ollama.get("models") or []) or "—"),
           len(ollama.get("models") or [])))
    lamps.append(
        '<div class="cell"><div class="cap">Приложение «Нейросотрудникѣ»</div>%s'
        '<div class="muted">http://127.0.0.1:8501 — здоровье /_stcore/health</div></div>'
        % _lamp(app.get("ok"), "ok — работает", "нет ответа: " + str(app.get("text", ""))[:60]))
    if git.get("ok"):
        same = git.get("same_branches")
        lamps.append(
            '<div class="cell"><div class="cap">Git</div>%s'
            '<div class="muted">%s · дерево %s</div></div>'
            % (_lamp(same is True, "main = diploma/hardening",
                     "ветки разошлись" if same is False else "не проверено"),
               _esc(git.get("head", "")),
               "чистое" if not git.get("dirty") else "есть изменённые файлы"))
    lc = state.get("last_check")
    lamps.append(
        '<div class="cell"><div class="cap">Проверки</div>%s'
        '<div class="muted">%s</div></div>'
        % (_lamp(bool(lc), "снимок проверок есть", "снимка нет"),
           _esc("%s (%s)" % (lc["name"], lc["time"]) if lc else "docs/evidence/checkall*")))

    stages = state["stages"]
    done = sum(1 for s in stages if s["kind"] == "done")
    partial = sum(1 for s in stages if s["kind"] == "partial")
    total = len(stages)
    kind_word = {"done": "готово", "partial": "частично", "open": "открыто"}
    stage_rows = "\n".join(
        '<tr class="%s"><td><b>%s</b></td><td>%s</td><td>%s</td><td>%s</td></tr>'
        % (s["kind"], _esc(s["number"]), _esc(s["name"]),
           _esc(kind_word[s["kind"]]), _esc(s["status"])) for s in stages)

    decisions = state["decisions"]
    decision_rows = "\n".join(
        '<tr><td>%s</td><td>%s</td><td>%s</td></tr>'
        % (_esc(r[0]), _esc(r[1][:260]), _esc(r[2][:200])) for r in decisions)

    commit_rows = "\n".join("<li><code>%s</code></li>" % _esc(x) for x in git.get("log") or [])
    command_rows = "\n".join(
        "<tr><td><b>%s</b></td><td>%s</td></tr>" % (_esc(a), _esc(b))
        for a, b in MULTITOOL_COMMANDS)

    goal_note = ""
    if dsh.get("ok") and dsh.get("goal"):
        goal_note = "Цель DSH: %s (%s)" % (dsh["goal"][:220], dsh.get("goal_phase") or "—")
    mt_note = ("порог «Сжать»: 60–70%% (сейчас %d%%)" % (mt.get("percent") or 0)
               if mt.get("ok") else "")
    dsh_state_text = "работает" if dsh.get("running") else "ждёт"
    dsh["state_text"] = dsh_state_text
    dsh_note = ("порог «Компакт»: 60–70%% (сейчас %d%%)" % (dsh.get("percent") or 0)
                if dsh.get("ok") else "")

    ctx_html = (
        '<div class="ctxrow">'
        + _context_card(mt, "multitool", "Сжать (MultiTool)",
                        "нажать — то же, что «Сжать» в окне «Контекст»",
                        note=mt_note)
        + _context_card(dsh, "dsh", "Компакт (DSH)",
                        "нажать — то же, что «Компакт» в окне кружка контекста",
                        note=(dsh_note + (" · " + goal_note if goal_note else "")))
        + '</div>')

    html_text = TEMPLATE.format(
        updated=_esc(state["at"]),
        lamps="\n".join(lamps),
        context=ctx_html,
        stage_progress="%d из %d готово, %d частично" % (done, total, partial),
        stage_bar='<div class="bar"><span style="width:%d%%"></span></div>'
                  % (round((done + partial * 0.5) * 100 / max(1, total)) if total else 0),
        stage_rows=stage_rows,
        decision_rows=decision_rows,
        commit_rows=commit_rows,
        command_rows=command_rows,
    )
    return html_text


TEMPLATE = """<!DOCTYPE html>
<html lang="ru">
<head>
<meta charset="utf-8">
<meta http-equiv="refresh" content="30">
<title>Пульт воеводы — Нейросотрудникѣ</title>
<style>
  * {{ box-sizing: border-box; }}
  body {{ margin: 0; font-family: "Segoe UI", Arial, sans-serif; font-size: 20px;
         background: #0f1720; color: #eaf1f8; line-height: 1.4; }}
  .wrap {{ max-width: 1500px; margin: 0 auto; padding: 22px 26px 60px; }}
  h1 {{ font-size: 40px; margin: 0 0 4px; }}
  h2 {{ font-size: 28px; margin: 34px 0 12px; color: #b8d4f0; }}
  h3 {{ font-size: 26px; margin: 0 0 8px; }}
  .top {{ display: flex; flex-wrap: wrap; gap: 16px; align-items: baseline;
          justify-content: space-between; }}
  .updated {{ font-size: 20px; color: #a9bdd2; }}
  .card {{ background: #17222e; border: 1px solid #2a3b4d; border-radius: 14px;
           padding: 18px 22px; }}
  .lamps {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(340px, 1fr));
            gap: 14px; margin-top: 16px; }}
  .cell {{ background: #17222e; border: 1px solid #2a3b4d; border-radius: 12px;
           padding: 14px 18px; }}
  .cap {{ font-size: 18px; color: #9fb6cc; margin-bottom: 4px; }}
  .lamp {{ display: inline-flex; align-items: center; gap: 10px; font-size: 22px;
           font-weight: 700; }}
  .lamp .dot {{ width: 22px; height: 22px; border-radius: 50%; display: inline-block;
                border: 2px solid #5a6b7d; }}
  .lamp.on .dot {{ background: #33d17a; border-color: #7df0b0;
                   box-shadow: 0 0 14px #33d17a; }}
  .lamp.on.busy .dot {{ background: #5aa9ff; border-color: #9dccff;
                        box-shadow: 0 0 14px #5aa9ff; }}
  .lamp.off .dot {{ background: #3a4654; }}
  .muted {{ color: #9fb6cc; font-size: 18px; }}
  .ctxrow {{ display: grid; grid-template-columns: 1fr 1fr; gap: 18px; }}
  @media (max-width: 1000px) {{ .ctxrow {{ grid-template-columns: 1fr; }} }}
  .ctx {{ border-width: 2px; }}
  .ctx.good {{ border-color: #2f8f5b; }}
  .ctx.warn {{ border-color: #c8931f; }}
  .ctx.high {{ border-color: #d9534f; }}
  .ctx.bad {{ border-color: #7a5a5a; }}
  .pctrow {{ display: flex; align-items: baseline; gap: 16px; flex-wrap: wrap; }}
  .big {{ font-size: 64px; font-weight: 800; letter-spacing: 1px; }}
  .of {{ font-size: 22px; color: #c6d6e6; }}
  .bar {{ height: 16px; background: #24323f; border-radius: 8px; overflow: hidden;
          margin: 10px 0 12px; }}
  .bar span {{ display: block; height: 100%; background: linear-gradient(90deg, #3aa0ff, #33d17a); }}
  .ctx.warn .bar span {{ background: linear-gradient(90deg, #f0b63a, #f7d26a); }}
  .ctx.high .bar span {{ background: linear-gradient(90deg, #e5534b, #ff8a80); }}
  .btnrow {{ display: flex; flex-wrap: wrap; align-items: center; gap: 12px; margin-top: 10px; }}
  .act {{ display: inline-block; font-size: 22px; font-weight: 700; padding: 8px 22px;
          border-radius: 10px; background: #2d6cdf; color: #fff; border: 0;
          cursor: pointer; font-family: inherit; }}
  .act:hover {{ background: #3f7ef0; }}
  .act:disabled {{ background: #3d4c5c; cursor: wait; }}
  .result {{ margin-top: 8px; font-size: 19px; min-height: 24px; }}
  .result.ok {{ color: #7df0b0; }}
  .result.bad {{ color: #ff9a8f; }}
  .note {{ margin-top: 10px; font-size: 18px; color: #ffd479; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 18px; }}
  td, th {{ border-bottom: 1px solid #2a3b4d; padding: 8px 10px; vertical-align: top;
            text-align: left; }}
  tr.done td:first-child {{ border-left: 6px solid #33d17a; }}
  tr.partial td:first-child {{ border-left: 6px solid #f0b63a; }}
  tr.open td:first-child {{ border-left: 6px solid #4a5a6a; }}
  tr.done td:nth-child(3) {{ color: #7df0b0; }}
  tr.partial td:nth-child(3) {{ color: #ffd479; }}
  tr.open td:nth-child(3) {{ color: #9fb6cc; }}
  code {{ color: #a9e0ff; }}
  details {{ margin-top: 12px; }}
  summary {{ cursor: pointer; font-size: 22px; font-weight: 700; }}
  footer {{ margin-top: 34px; color: #9fb6cc; font-size: 17px; }}
  a {{ color: #7dc4ff; }}
</style>
</head>
<body>
<div class="wrap">
  <div class="top">
    <h1>Пульт воеводы · Нейросотрудникѣ</h1>
    <div class="updated">Обновлено: {updated} · автообновление каждые 30 с</div>
  </div>

  <h2>Лампочки</h2>
  <div class="lamps">
{lamps}
  </div>

  <h2>Окна контекста</h2>
  {context}

  <h2>Этапы этапа 7 и задачи</h2>
  <div class="card">
    <div class="muted">Прогресс: {stage_progress}</div>
    {stage_bar}
    <table>
      <tr><th>№</th><th>Пункт</th><th>Статус</th><th>Что сделано / что нужно</th></tr>
{stage_rows}
    </table>
  </div>

  <h2>Последние решения (docs/decision-log.md)</h2>
  <div class="card">
    <table>
      <tr><th>Дата</th><th>Решение</th><th>Почему</th></tr>
{decision_rows}
    </table>
  </div>

  <h2>Git</h2>
  <div class="card">
    <ul>
{commit_rows}
    </ul>
    <div class="muted">Полный путь: <code>C:\\Users\\w4000\\EIW_ЛАБ\\english</code> ·
      GitHub: <code>https://github.com/W402E/neuro-employee</code></div>
  </div>

  <h2>Команды MultiTool (клавиша «/»)</h2>
  <div class="card">
    <details>
      <summary>Показать команды и подсказки</summary>
      <table>
        <tr><th>Команда</th><th>Что делает</th></tr>
{command_rows}
      </table>
    </details>
  </div>

  <footer>
    Файл: <code>C:\\Users\\w4000\\EIW_ЛАБ\\english\\docs\\dashboard.html</code> ·
    обновляет <code>tools\\dashboard.py</code> (запуск:
    <code>.venv\\Scripts\\python.exe tools\\dashboard.py</code>, сервер
    <code>http://127.0.0.1:8502/</code>) · секреты и токены в файл не пишутся.
  </footer>
</div>
<script>
async function runAction(which) {{
  const btn = document.getElementById('btn-' + which);
  const box = document.getElementById('result-' + which);
  if (!btn || !box) return;
  btn.disabled = true;
  box.className = 'result';
  box.textContent = 'Выполняю…';
  try {{
    const r = await fetch('/api/compact/' + which, {{ method: 'POST' }});
    const j = await r.json();
    box.textContent = j.message || (j.ok ? 'Готово' : 'Ошибка');
    box.className = 'result ' + (j.ok ? 'ok' : 'bad');
    if (j.ok) {{
      setTimeout(function () {{ location.reload(); }}, 5000);
    }} else {{
      btn.disabled = false;
    }}
  }} catch (e) {{
    box.textContent = 'Сервер пульта не ответил: ' + e;
    box.className = 'result bad';
    btn.disabled = false;
  }}
}}
</script>
</body>
</html>
"""


def write_dashboard(state=None):
    state = state or collect_state()
    text = render(state)
    temp = DASHBOARD.with_suffix(".tmp")
    temp.write_text(text, encoding="utf-8")
    os.replace(temp, DASHBOARD)
    _CACHE["html"] = text
    _CACHE["state"] = state
    _CACHE["at"] = state.get("at", "")
    return state


def _refresh_loop(interval):
    while True:
        try:
            write_dashboard()
        except Exception as exc:      # noqa: BLE001
            print("dashboard refresh error:", exc)
        time.sleep(max(5, interval))


class DashboardHandler(http.server.BaseHTTPRequestHandler):
    """Локальный сервер пульта: страница и кнопки «Сжать»/«Компакт»."""

    def log_message(self, *args):      # noqa: D102
        return

    def _send(self, code, body, ctype):
        if isinstance(body, str):
            body = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, payload, code=200):
        self._send(code, json.dumps(payload, ensure_ascii=False),
                   "application/json; charset=utf-8")

    def do_GET(self):      # noqa: N802
        path = self.path.split("?")[0]
        if path in ("/", "/index.html", "/dashboard.html"):
            if not _CACHE.get("html"):
                write_dashboard()
            self._send(200, _CACHE["html"], "text/html; charset=utf-8")
        elif path == "/api/state":
            state = _CACHE.get("state") or {}
            self._json({"ok": True, "at": _CACHE.get("at"),
                        "dsh": state.get("dsh"), "multitool": state.get("multitool")})
        elif path == "/api/health":
            self._json({"ok": True, "at": _CACHE.get("at")})
        else:
            self._send(404, "not found", "text/plain; charset=utf-8")

    def do_POST(self):      # noqa: N802
        path = self.path.split("?")[0]
        if path == "/api/compact/multitool":
            result = compact_multitool()
        elif path == "/api/compact/dsh":
            result = compact_dsh()
        else:
            self._json({"ok": False, "message": "Неизвестное действие"}, 404)
            return
        self._json(result)
        threading.Thread(target=lambda: _safe_refresh(8), daemon=True).start()


def _safe_refresh(delay):
    time.sleep(delay)
    try:
        write_dashboard()
    except Exception:      # noqa: BLE001
        pass


def main(argv=None):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:      # noqa: BLE001
        pass
    parser = argparse.ArgumentParser(description="Пульт воеводы — HTML-щиток")
    parser.add_argument("--once", action="store_true",
                        help="собрать файл один раз и выйти")
    parser.add_argument("--interval", type=int, default=30,
                        help="период обновления, с")
    parser.add_argument("--port", type=int, default=DASHBOARD_PORT,
                        help="порт локального сервера пульта")
    args = parser.parse_args(argv)
    if args.once:
        state = write_dashboard()
        print("[%s] dashboard обновлён -> %s | DSH %s%% | MultiTool %s%% | git %s"
              % (state["at"], DASHBOARD, state["dsh"].get("percent"),
                 state["multitool"].get("percent"),
                 (state["git"].get("head") or "")[:24]))
        return 0
    state = write_dashboard()
    print("Пульт воеводы: http://%s:%d/ (обновление %d с) | DSH %s%% | MultiTool %s%%"
          % (DASHBOARD_HOST, args.port, args.interval, state["dsh"].get("percent"),
             state["multitool"].get("percent")))
    thread = threading.Thread(target=_refresh_loop, args=(args.interval,), daemon=True)
    thread.start()
    server = http.server.ThreadingHTTPServer((DASHBOARD_HOST, args.port),
                                             DashboardHandler)
    server.daemon_threads = True
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
