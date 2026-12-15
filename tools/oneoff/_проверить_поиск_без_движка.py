# -*- coding: utf-8 -*-
import sys, time
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import core

records = core.load_base()
q = "Кто обеспечивает надлежащее содержание дымовых и вентиляционных каналов?"

print("== облако: движка нет ==")
t = time.time()
try:
    got = core.search_base(q, records, engine="http://127.0.0.1:9")
    print("НЕ УПАЛО, найдено:", len(got), "за %.2f с" % (time.time()-t))
    for item in got:
        print(" ·", item["document"][:40], "|", item["clause"], "|", item["how"], "|", round(item["score"], 3))
except Exception as problem:
    print("УПАЛО:", type(problem).__name__, problem)

print()
print("== дом: движок есть ==")
print("движок жив:", core.engine_live())
t = time.time()
try:
    got = core.search_base(q, records)
    print("найдено:", len(got), "за %.2f с" % (time.time()-t))
    for item in got:
        print(" ·", item["document"][:40], "|", item["clause"], "|", item["how"], "|", round(item["score"], 3))
except Exception as problem:
    print("УПАЛО:", type(problem).__name__, problem)

print()
print("== второй прогон: векторы из памяти ==")
t = time.time()
core.search_base(q, records)
print("за %.2f с" % (time.time()-t))
