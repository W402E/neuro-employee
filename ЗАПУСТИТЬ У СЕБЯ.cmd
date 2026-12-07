@echo off
chcp 65001 >nul
title Нейро-сотрудник — запуск у себя
cd /d "%~dp0"

echo ============================================
echo   Нейро-сотрудник — запуск на этом компьютере
echo ============================================
echo.

where python >nul 2>nul
if errorlevel 1 (
  echo Не найден Python. Проверьте установку.
  pause
  exit /b 1
)

echo Проверяю движок Оллама (порт 11434)...
powershell -NoProfile -Command "try { $r = Invoke-WebRequest -Uri 'http://127.0.0.1:11434/api/tags' -UseBasicParsing -TimeoutSec 3; Write-Host '  движок отвечает: модель будет работать' } catch { Write-Host '  движок не отвечает — поиск и расчёт работают, ответ модели нет' }"

echo.
echo Открываю приложение в браузере: http://localhost:8501
start "" "http://localhost:8501"
echo.
echo Чтобы остановить — закройте это окно или нажмите Ctrl+C.
echo.
python -m streamlit run app.py --server.port 8501 --browser.gatherUsageStats false

pause
