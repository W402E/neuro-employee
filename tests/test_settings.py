# -*- coding: utf-8 -*-
"""Настройки из окружения: приоритет переменной, безопасные значения по умолчанию."""
import importlib
import os
import subprocess
import sys
from pathlib import Path

import settings

ROOT = Path(__file__).resolve().parents[1]


def clear_project_env(monkeypatch):
    for name in settings.ENV_NAMES:
        monkeypatch.delenv(name, raising=False)
    importlib.reload(settings)


def test_defaults_without_environment(monkeypatch):
    clear_project_env(monkeypatch)
    assert settings.ollama_url() == "http://127.0.0.1:11434"
    assert settings.ollama_text_model() == "qwen2.5:3b"
    assert settings.ollama_vector_model() == "bge-m3"
    assert settings.tesseract_path().endswith("tesseract.exe")
    assert settings.vision_enabled() is True
    assert settings.vision_model() == "qwen2.5vl:3b"
    assert settings.max_upload_mb() == 50
    assert Path(settings.data_dir()).name == "data"
    assert Path(settings.temp_dir()).is_dir()
    assert settings.log_level() == "WARNING"


def test_environment_overrides_defaults(monkeypatch):
    monkeypatch.setenv("OLLAMA_URL", "http://127.0.0.1:9999/")
    monkeypatch.setenv("OLLAMA_TEXT_MODEL", "test-text-model")
    monkeypatch.setenv("OLLAMA_VECTOR_MODEL", "test-vector-model")
    monkeypatch.setenv("TESSERACT_PATH", r"D:\Tesseract\tesseract.exe")
    monkeypatch.setenv("ENABLE_VISION", "0")
    monkeypatch.setenv("VISION_MODEL", "test-vision-model")
    monkeypatch.setenv("MAX_UPLOAD_MB", "77")
    monkeypatch.setenv("DATA_DIR", r"D:\data")
    monkeypatch.setenv("TEMP_DIR", str(Path.cwd()))
    monkeypatch.setenv("LOG_LEVEL", "debug")

    assert settings.ollama_url() == "http://127.0.0.1:9999"
    assert settings.ollama_text_model() == "test-text-model"
    assert settings.ollama_vector_model() == "test-vector-model"
    assert settings.tesseract_path() == r"D:\Tesseract\tesseract.exe"
    assert settings.vision_enabled() is False
    assert settings.vision_model() == "test-vision-model"
    assert settings.max_upload_mb() == 77
    assert settings.data_dir() == r"D:\data"
    assert settings.temp_dir() == str(Path.cwd())
    assert settings.log_level() == "DEBUG"


def test_bad_upload_limit_falls_back(monkeypatch):
    monkeypatch.setenv("MAX_UPLOAD_MB", "not-a-number")
    assert settings.max_upload_mb() == 50


def run_python(code, env):
    return subprocess.run([sys.executable, "-c", code], cwd=str(ROOT), env=env,
                          capture_output=True, text=True, encoding="utf-8",
                          errors="replace", timeout=180)


def test_modules_import_without_project_environment():
    env = os.environ.copy()
    for name in settings.ENV_NAMES:
        env.pop(name, None)
    code = ("import core, recognition, laws, blanks, codes, glossary, check_base, schema;"
            "print(core.ENGINE_URL); print(core.TEXT_MODEL); print(core.VECTOR_MODEL);"
            "print(core.BASE_PATH)")
    result = run_python(code, env)
    assert result.returncode == 0, result.stderr
    assert "http://127.0.0.1:11434" in result.stdout
    assert "qwen2.5:3b" in result.stdout
    assert "bge-m3" in result.stdout
    assert Path(core_path := result.stdout.strip().splitlines()[-1]).exists(), core_path


def test_modules_take_environment_values(tmp_path):
    env = os.environ.copy()
    env["OLLAMA_URL"] = "http://127.0.0.1:9999/"
    env["OLLAMA_TEXT_MODEL"] = "test-text"
    env["OLLAMA_VECTOR_MODEL"] = "test-vector"
    env["DATA_DIR"] = str(tmp_path)
    code = ("import core, recognition;"
            "print(core.ENGINE_URL); print(core.TEXT_MODEL); print(core.VECTOR_MODEL);"
            "print(recognition.tesseract_path())")
    result = run_python(code, {**env, "TESSERACT_PATH": sys.executable})
    assert result.returncode == 0, result.stderr
    lines = result.stdout.strip().splitlines()
    assert lines[:3] == ["http://127.0.0.1:9999", "test-text", "test-vector"]
    assert lines[3] == sys.executable


def test_app_runs_without_project_environment():
    env = os.environ.copy()
    for name in settings.ENV_NAMES:
        env.pop(name, None)
    code = ("from streamlit.testing.v1 import AppTest;"
            "test = AppTest.from_file('app.py', default_timeout=180);"
            "test.run();"
            "assert not test.exception, [str(item) for item in test.exception];"
            "print('APP_OK')")
    result = run_python(code, env)
    assert result.returncode == 0, result.stderr
    assert "APP_OK" in result.stdout
