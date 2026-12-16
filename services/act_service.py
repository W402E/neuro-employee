# -*- coding: utf-8 -*-
"""Акт: сборка текста черновика через сервис, без Streamlit."""
import core


def build_act(fields, document_name="", masks=()):
    """Черновик акта; значения с масками скрываются, структура сохраняется."""
    return core.build_act_text(fields, document_name, masks)
