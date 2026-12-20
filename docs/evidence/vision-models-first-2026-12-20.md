# Видящие модели — замер — 2026-12-20T13:51:45

Модели: qwen3-vl:2b, qwen2.5vl:3b; фото: local_photo_01, local_photo_02.
Вызов: локальная Ollama `/api/chat`, одна картинка за вызов, `temperature=0`, `num_predict=160`, `num_ctx=4096`; для qwen3-vl `think=false`.

| Модель | Фото | Итог | Время, с | Знаков | Цифр | Строк | Ответ из |
|---|---|---|---:|---:|---:|---:|---|
| qwen3-vl:2b | local_photo_01 | ok | 79.48 | 507 | 10 | 4 | thinking |
| qwen3-vl:2b | local_photo_02 | ok | 18.34 | 515 | 0 | 3 | thinking |
| qwen2.5vl:3b | local_photo_01 | ok | 106.45 | 347 | 2 | 19 | content |
| qwen2.5vl:3b | local_photo_02 | ok | 28.49 | 385 | 2 | 21 | content |

Сырые ответы лежат вне git: `tests/corpus_local/vision-results/`.
