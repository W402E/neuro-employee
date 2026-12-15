# -*- coding: utf-8 -*-
"""Лимиты обработки документов: чтобы большая загрузка не уронила приложение."""
MAX_PAGES = 30
MAX_RENDER_DPI = 200
OCR_TIMEOUT_SECONDS = 120
TARGET_PIXELS = 2000


def render_factor(longest_points, pixels=TARGET_PIXELS):
    """Во сколько раз увеличивать страницу PDF при рендере (не выше 200 DPI)."""
    longest = max(float(longest_points or 1), 1.0)
    return min(3.0, pixels / longest, MAX_RENDER_DPI / 72.0)
