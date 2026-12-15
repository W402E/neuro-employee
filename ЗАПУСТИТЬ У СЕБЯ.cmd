@echo off
chcp 65001 >nul
setlocal
title Нейро-сотрудник — запуск на этом компьютере
cd /d "%~dp0"
set "PYTHONUTF8=1"
set "PYTHONIOENCODING=utf-8"

if not exist ".venv\Scripts\python.exe" (
  echo Создаю окружение .venv...
  where py >nul 2>nul
  if errorlevel 1 (
    python -m venv .venv
  ) else (
    py -3 -m venv .venv
  )
)

if not exist ".venv\Scripts\python.exe" (
  echo Не удалось создать .venv. Нужен Python 3.10 или новее.
  pause
  exit /b 1
)

if not exist ".venv\Scripts\pytest.exe" (
  echo Устанавливаю зависимости один раз...
  ".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -r requirements-dev.txt
  if errorlevel 1 (
    echo Установка не удалась. Проверьте интернет и повторите.
    pause
    exit /b 1
  )
)

echo Проверяю проект...
".venv\Scripts\python.exe" tools\check_all.py
if errorlevel 1 (
  echo Проверки не прошли — запуск остановлен.
  pause
  exit /b 1
)

echo Проверяю локальный движок Оллама (порт 11434)...
powershell -NoProfile -Command "try { $r = Invoke-WebRequest -Uri 'http://127.0.0.1:11434/api/tags' -UseBasicParsing -TimeoutSec 3; Write-Host '  движок отвечает: модель будет работать' } catch { Write-Host '  движок не отвечает — поиск и расчёт работают, ответ модели нет' }"

echo.
echo Открываю приложение в браузере: http://127.0.0.1:8501
if not defined NEURO_NO_BROWSER (
  start "" "http://127.0.0.1:8501"
)
echo.
echo Чтобы остановить — закройте это окно или нажмите Ctrl+C.
echo.
".venv\Scripts\python.exe" -m streamlit run app.py --server.port 8501
pause
