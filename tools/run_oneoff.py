# -*- coding: utf-8 -*-
"""Запуск одноразового скрипта из tools/oneoff так, будто он лежит в корне проекта.

Пример:  python tools\\run_oneoff.py _прогон_страниц.py
"""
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
    source = script.read_text(encoding="utf-8")
    # __file__ как у прежнего файла в корне: относительные пути внутри скриптов
    # (AppTest.from_file("app.py") и т. п.) снова работают.
    namespace = {
        "__name__": "__main__",
        "__file__": str(ROOT / script.name),
        "__package__": None,
        "__cached__": None,
    }
    exec(compile(source, str(ROOT / script.name), "exec"), namespace)  # noqa: S102
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
