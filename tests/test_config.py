# -*- coding: utf-8 -*-
"""Контур приложения: настройки Streamlit только для этого компьютера.

Тест читает `.streamlit/config.toml` и падает, если вернули небезопасное значение.
"""
from pathlib import Path

try:                       # Python 3.11+
    import tomllib
except ModuleNotFoundError:  # pragma: no cover — Python 3.10
    import tomli as tomllib  # type: ignore[no-redef]

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / ".streamlit" / "config.toml"


def load_config():
    with CONFIG.open("rb") as handle:
        return tomllib.load(handle)


def test_server_is_local_only():
    server = load_config()["server"]
    assert server["address"] == "127.0.0.1"
    assert server["headless"] is True
    assert server["fileWatcherType"] == "none"
    assert server["maxUploadSize"] == 50


def test_telemetry_is_off():
    browser = load_config()["browser"]
    assert browser["gatherUsageStats"] is False


def test_no_tracebacks_no_deploy_no_export():
    client = load_config()["client"]
    assert client["toolbarMode"] == "viewer"
    assert client["showErrorDetails"] == "none"
    assert client["disableDataExport"] is True


def test_logger_level():
    assert load_config()["logger"]["level"] == "warning"


def test_theme_uses_app_palette():
    theme = load_config()["theme"]
    assert theme["base"] == "light"
    assert theme["primaryColor"] == "#1f5f9e"
    assert theme["backgroundColor"] == "#f7f9fc"
    assert theme["secondaryBackgroundColor"] == "#eef4fa"
    assert theme["textColor"] == "#15233a"
