# -*- coding: utf-8 -*-
"""Ищем в интерфейсе слова латиницей — их надо перевести для пользователя."""
import re
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

for name in ("app.py", "reader.py", "laws.py", "title_page.py"):
    source = open(name, encoding="utf-8").read()
    found = []
    for match in re.finditer(r"""["']([^"'\n]{3,90})["']""", source):
        text = match.group(1)
        if re.search(r"[A-Za-z]{3,}", text) and not re.search(r"[А-Яа-яЁё]", text):
            line = source[:match.start()].count("\n") + 1
            found.append((line, text))
    print("=== %s: %d" % (name, len(found)))
    for line, text in found[:40]:
        print("  стр.%d | %s" % (line, text))
