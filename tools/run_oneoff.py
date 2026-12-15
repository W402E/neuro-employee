# -*- coding: utf-8 -*-
"""Запуск одноразового скрипта из tools/oneoff так, будто он лежит в корне проекта.

Пример:  python tools\\run_oneoff.py _прогон_страниц.py
"""
import runpy
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ONEOFF = Path(__file__).resolve().parent / "oneoff"


def main():
    if len(sys.argv) < 2:
        print("Укажите имя скрипта: python tools\\run_oneoff.py _имя.py")
        return 1
    script = ONEOFF / sys.argv[1]
    if not script.is_file():
        print("Файл не найден: %s" % script)
        return 1
    sys.path.insert(0, str(ROOT))
    sys.argv = [str(script)] + sys.argv[2:]
    runpy.run_path(str(script), run_name="__main__")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
