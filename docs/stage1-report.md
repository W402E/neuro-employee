# ОТЧЁТ ПО ЭТАПУ 1 — 15.12.2026

Ветка `diploma/hardening`, точка отката `pre-diploma` (тег на `ad58a07`).
Правки только в этой ветке; push не делался.

## 1. Что сделано (по пунктам промпта)

| Пункт | Результат |
|---|---|
| 1.1 Контур | `.streamlit/config.toml`: `127.0.0.1`, headless, watcher none, 50 МБ, без телеметрии, без трассировок, без Deploy, без экспорта, лог `warning`, цвета приложения; тест `tests/test_config.py` |
| 1.2 Окружение | `settings.py`, `.env.example`; `OLLAMA_*`, `TESSERACT_PATH`, `MAX_UPLOAD_MB`, `DATA_DIR`, `TEMP_DIR`, `LOG_LEVEL`; пустое окружение — тесты |
| 1.3 `.env.example` | создан, комментарии на русском, секретов нет |
| 1.4 Зависимости | `requirements.txt` — диапазоны, `requirements-dev.txt`, `requirements.lock`; установка в venv описана в README |
| 1.5 Лицензия | MIT (`LICENSE`), раздел README «Автор и лицензия» |
| 1.6 AGENTS.md | создан: русский интерфейс, латиница в коде, «модель предлагает — правило решает», запрет сети, где данные, как проверять |
| 1.7 README | «Запуск на Windows», venv, Ollama, Tesseract, пустое окружение, новые модули, одна команда проверок |
| 1.8 Запуск | `ЗАПУСТИТЬ У СЕБЯ.cmd`: venv, установка при первом запуске, `check_all`, проверка Ollama, запуск; `NEURO_NO_BROWSER=1` для проверки без браузера |
| 1.9 Тесты | `tests/`: config, temp, settings, codes, documents, limits, logs, knowledge, quotes, privacy, no_network, degradation; старые самопроверки на месте |
| 1.10 Вход проверок | `tools/check_all.py`: compileall → test_selfcheck → check_base → schema → pytest |
| 1.11 CI | `.github/workflows/ci.yml`: Ubuntu/Windows × Python 3.10/3.12; отдельная Windows-проверка в папке с кириллицей; кэш pip; лимит 10 минут |
| 1.12 Лимиты | сигнатура файла (magic bytes), страницы ≤30, рендер ≤200 DPI, OCR ≤120 с на страницу, размер из окружения; понятные ошибки `DocumentError` |
| 1.13 Гигиена | 38 `_*.py` перенесены в `tools/oneoff/` (не удалены); `tools/README.md`, `tools/run_oneoff.py` |
| 1.14 Логи | `logging_utils.py`: тип, размер, страницы, код ошибки, длительность; без текста документа и имён файлов; тест `tests/test_logs.py` |
| P2 | устаревший `use_container_width` заменён на `width="stretch"` (19 мест); удалена мёртвая `document_toolbar` с несуществующей константой |

## 2. Команды и фактический вывод (15.12.2026)

Полные выводы — в `docs/evidence/`:

- `stage1-checkall-2026-12-15.txt` — `tools/check_all.py`, код 0: compileall OK, test_selfcheck OK (0 провалов),
  check_base OK (19 из 19), schema OK (проблем 0), pytest **54 passed**;
- `stage1-ruff-2026-12-15.txt` — `ruff check .`: **All checks passed!**;
- `stage1-cmd-log-2026-12-15.txt` — запуск через `ЗАПУСТИТЬ У СЕБЯ.cmd`: проверки OK, Ollama отвечает,
  Streamlit открыт на `http://127.0.0.1:8501`;
- `pages-2026-12-15.txt` — 14 из 14 страниц без ошибок, без предупреждения `use_container_width`;
- `cyrillic-path-pytest-2026-12-15.txt` — тесты из папки с русским именем (как CI-задача
  `russian-path`): **54 passed** за 8,52 с.

После запуска через cmd: слушает только `127.0.0.1:8501`, `/_stcore/health` → `ok`.

## 3. Файлы

Созданы (главные): `settings.py`, `limits.py`, `document_io.py`, `logging_utils.py`,
`.env.example`, `requirements-dev.txt`, `requirements.lock`, `LICENSE`, `AGENTS.md`,
`pyproject.toml`, `.github/workflows/ci.yml`, `tools/check_all.py`, `tools/run_oneoff.py`,
`tools/README.md`, `docs/stage1-report.md`, `tests/test_*.py` (12 файлов),
`docs/evidence/stage1-*`, `docs/evidence/pages-2026-12-15.txt`.

Изменены: `.streamlit/config.toml`, `.gitignore`, `.gitattributes`, `README.md`,
`ЗАПУСТИТЬ У СЕБЯ.cmd`, `app.py`, `core.py`, `recognition.py`, `laws.py`, `schema.py`,
`glossary.py`, `codes.py`, `check_base.py`, `blanks.py`, `table_grid.py`, `README`-связанные доки.

Перенесены: 38 одноразовых `_*.py` из корня в `tools/oneoff/` (переименование, содержимое не менялось).

Полный список путей: `git diff --name-status pre-diploma..HEAD`.

## 4. Что не сделано и ограничения

- CI создан, но на GitHub не запускался: push требует разрешения пользователя.
- `requirements.lock` собран по дереву зависимостей рабочего окружения (Python 3.12.5, Windows),
  а не чистым `pip freeze` нового venv; это оговорено в шапке файла.
- `.cmd` проверен с `NEURO_NO_BROWSER=1`; ветка открытия браузера в тесте не выполнялась.
- Лимит DPI и таймаут OCR проверены модульными тестами; долгие реальные сканы не замерялись.
- Пункты «вопрос 9 — старые хвосты» и этап 4 (не отправлен) остаются за пользователем.

## 5. Риски

- Изменение поведения на ошибках загрузки: теперь `DocumentError` показывает русский текст и совет
  вместо попытки OCR повреждённого файла; сценарии успешной работы проверены 14/14 страниц.
- Перенесённые скрипты запускаются через `tools/run_oneoff.py`; прямые старые команды из `ХОД.md`
  нужно заменять на этот вызов.
- CI на Ubuntu может отличаться по шрифтам/путям; локально проверено только на Windows.

## 6. Следующий шаг

После `/compact` — **этап 2** (метрики): по промпту его проектирование ведёт
`deepseek-v4-pro`; без отдельного слова пользователя этап 2 не начинаю.
