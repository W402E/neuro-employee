# -*- coding: utf-8 -*-
"""Прогон приложения без браузера: Streamlit AppTest (30.11.2026).

Проверяет, что главная страница и страница закона собираются без ошибок,
и что на странице закона есть выбор бланка и одна главная кнопка скачивания.
"""
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from streamlit.testing.v1 import AppTest      # noqa: E402


def проверить(подпись, параметры=None):
    тест = AppTest.from_file("app.py", default_timeout=180)
    if параметры:
        for ключ, значение in параметры.items():
            тест.query_params[ключ] = значение
    тест.run()
    ошибки = тест.exception
    print("=== %s" % подпись)
    print("   ошибок: %d" % len(ошибки))
    for ошибка in ошибки[:3]:
        print("   ", ошибка.value)
    print("   кнопок: %d | списков выбора: %d | загрузок: %d"
          % (len(тест.button), len(тест.selectbox), len(тест.get("download_button"))))
    подписи_кнопок = [кнопка.label for кнопка in тест.button][:8]
    print("   подписи кнопок:", подписи_кнопок)
    списки = [список.label for список in тест.selectbox]
    print("   подписи списков:", списки)
    загрузки = [элемент.label for элемент in тест.get("download_button")]
    print("   подписи скачивания:", загрузки)
    return тест


проверить("главная страница")
проверить("страница закона — Правила 170", {"law": "pp_170_2003.txt"})
