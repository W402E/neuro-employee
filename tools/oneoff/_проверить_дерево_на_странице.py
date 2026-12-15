# -*- coding: utf-8 -*-
"""Проверка: дерево действительно попадает на страницу (30.11.2026)."""
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from streamlit.testing.v1 import AppTest      # noqa: E402

тест = AppTest.from_file("app.py", default_timeout=300)
тест.run()
блоки = [элемент.value for элемент in тест.markdown]
всего = "\n".join(блоки)
print("блоков markdown:", len(блоки))
print("в них есть <details>:", "<details" in всего)
print("есть <summary>:", "<summary" in всего)
print("ссылок ?page=:", всего.count("?page="))
print("высота дерева задана:", "height: 780px" in всего)
print("ошибок:", len(тест.exception))

карта = AppTest.from_file("app.py", default_timeout=300)
карта.query_params["page"] = "map"
карта.run()
карта_текст = "\n".join(элемент.value for элемент in карта.markdown)
print("\nстраница карты — <details>:", "<details" in карта_текст,
      "| кнопок:", len(карта.button), "| ошибок:", len(карта.exception))
