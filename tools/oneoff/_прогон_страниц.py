# -*- coding: utf-8 -*-
"""Прогон всех страниц карты сайта без браузера (30.11.2026)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from streamlit.testing.v1 import AppTest      # noqa: E402

import sitemap                                # noqa: E402

ПРОВЕРИТЬ = [ключ for ключ, номер, название, пояснение, кому in sitemap.PAGES]

итог = {"ок": 0, "сшибки": 0}
for ключ in ПРОВЕРИТЬ:
    тест = AppTest.from_file(str(ROOT / "app.py"), default_timeout=300)
    if ключ not in ("home",):
        тест.query_params["page"] = ключ
    тест.run()
    ошибок = len(тест.exception)
    итог["ок" if not ошибок else "сшибки"] += 1
    print("%-10s ошибок %d | кнопок %2d | вкладок %d | полей ввода %2d | загрузок %d"
          % (ключ, ошибок, len(тест.button), len(тест.tabs), len(тест.number_input),
             len(тест.get("download_button"))))
    for ошибка in тест.exception[:2]:
        print("    ", ошибка.value[:180])

print("\nитог: страниц без ошибок %d, с ошибками %d" % (итог["ок"], итог["сшибки"]))
