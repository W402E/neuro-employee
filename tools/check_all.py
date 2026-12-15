# -*- coding: utf-8 -*-
"""Один вход для всех проверок проекта.

Запуск:  .venv\\Scripts\\python.exe tools\\check_all.py
Порядок: compileall -> test_selfcheck -> check_base -> schema -> pytest.
Возвращает 0, если всё зелёное, и 1 при первом провале.
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def run_step(name, command):
    print("== " + name)
    result = subprocess.run(command, cwd=str(ROOT), capture_output=True,
                            text=True, encoding="utf-8", errors="replace")
    output = (result.stdout or "") + (result.stderr or "")
    if output.strip():
        print(output.rstrip())
    ok = result.returncode == 0
    print("-> " + ("OK" if ok else "ПРОВАЛ (код %d)" % result.returncode))
    print()
    return ok


def main():
    steps = [
        ("compileall", [sys.executable, "-m", "compileall", "-q", "."]),
        ("test_selfcheck", [sys.executable, "test_selfcheck.py"]),
        ("check_base", [sys.executable, "check_base.py"]),
        ("schema", [sys.executable, "schema.py"]),
        ("pytest", [sys.executable, "-m", "pytest", "-q"]),
    ]
    results = []
    for name, command in steps:
        results.append((name, run_step(name, command)))
    print("ИТОГ:")
    for name, ok in results:
        print("  %-14s %s" % (name, "OK" if ok else "ПРОВАЛ"))
    return 0 if all(ok for _, ok in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
