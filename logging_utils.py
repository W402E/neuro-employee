# -*- coding: utf-8 -*-
"""Журнал: только безопасные поля — тип, размер, код ошибки, длительность."""
import logging

import settings

LOGGER_NAME = "neuro_employee"
_CONFIGURED = False


def configure_logging():
    """Включить журнал один раз; уровень берётся из LOG_LEVEL."""
    global _CONFIGURED
    if _CONFIGURED:
        return
    level = getattr(logging, settings.log_level(), logging.WARNING)
    logging.basicConfig(level=level, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    logging.getLogger(LOGGER_NAME).setLevel(level)
    _CONFIGURED = True


def get_logger(component):
    return logging.getLogger(LOGGER_NAME + "." + component)
