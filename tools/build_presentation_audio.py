# -*- coding: utf-8 -*-
"""Озвучить 12 слайдов защитной презентации локальными голосами.

Текст берётся из заметок докладчика в docs/presentation-plan.md. Для голоса
заменяются только обозначения (Нейросотрудникѣ → Нейросотрудник, F1 → эф один,
qwen2.5:3b → куэн два точка пять, три би и т.п.); смысл заметок не меняется.
Синтез — Silero через C:\\Users\\w4000\\EIW_TTS\\src\\tts_core.py, без интернета
и без edge-tts. Результат — static/presentation/audio/slide-XX-f.mp3 и -m.mp3.

Запуск из корня проекта (нужен интерпретатор, где установлены torch, silero,
soundfile; это не .venv проекта):
    C:\\Users\\w4000\\AppData\\Local\\Programs\\Python\\Python312\\python.exe ^
        tools\\build_presentation_audio.py
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLAN = ROOT / "docs" / "presentation-plan.md"
AUDIO_DIR = ROOT / "static" / "presentation" / "audio"
DOC = ROOT / "docs" / "presentation-audio.md"
EVIDENCE = ROOT / "docs" / "evidence" / ("presentation-audio-%s.txt" % date.today().isoformat())
TTS_SRC = Path(r"C:\Users\w4000\EIW_TTS\src")

# Только произношение. Смысл заметок не меняется.
REPLACEMENTS = [
    ("Нейросотрудникѣ", "Нейросотрудник"),
    ("qwen2.5:3b", "куэн два точка пять, три би"),
    ("bge-m3", "бэ-гэ-е эм три"),
    ("127.0.0.1", "сто двадцать семь точка ноль ноль один"),
    ("040000000", "ноль четыреста ноль ноль ноль ноль ноль ноль ноль"),
    ("F1", "эф один"),
    ("QR", "кью-ар"),
    ("API", "эй-пи-ай"),
    ("Streamlit", "Стримлит"),
    ("Tesseract", "Тессеракт"),
    ("ТСЖ", "тэ-эс-жэ"),
    ("ЖКХ", "жэ-ка-ха"),
    ("СНИЛС", "снилс"),
    ("ОГРНИП", "о-гэ-эр-эн-и-пэ"),
    ("ОГРН", "о-гэ-эр-эн"),
    ("ИНН", "и-эн-эн"),
    ("ОКУД", "о-куд"),
    ("КПП", "ка-пэ-пэ"),
    ("БИК", "бик"),
]


def notes_from_plan():
    text = PLAN.read_text(encoding="utf-8")
    sections = re.split(r"(?m)^## Слайд ", text)[1:]
    notes = []
    for section in sections:
        match = re.search(r"\*\*Заметки[^\n]*:\*\*\s*\n(.*?)(?=\n\*\*Доказательство|\Z)",
                          section, re.S)
        if not match:
            raise SystemExit("В разделе нет заметок: %s" % section[:60])
        notes.append(" ".join(line.strip() for line in match.group(1).splitlines()))
    if len(notes) != 12:
        raise SystemExit("Ожидалось 12 заметок, найдено %d" % len(notes))
    return notes


def speech_text(note):
    text = note
    for source, target in REPLACEMENTS:
        text = text.replace(source, target)
    text = text.replace(":", ",")
    return text


def make_tts_engine():
    if not TTS_SRC.is_dir():
        raise SystemExit("Нет папки локального TTS: %s" % TTS_SRC)
    if str(TTS_SRC) not in sys.path:
        sys.path.insert(0, str(TTS_SRC))
    # Silero ищет latest_silero_models.yml рядом с текущей папкой. Работаем из
    # папки TTS, чтобы не оставлять этот служебный файл в корне проекта.
    os.chdir(TTS_SRC)
    try:
        import tts_core                       # noqa: PLC0415
    except Exception as problem:              # noqa: BLE001 — покажем, что не установлено
        raise SystemExit("Не удалось загрузить локальный TTS (%s). Запустите скрипт "
                         "интерпретатором, где есть torch, silero, soundfile: %s"
                         % (type(problem).__name__, problem))
    return tts_core


def wav_to_mp3(tts_core, wav_bytes):
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        tts_core._ensure_ffmpeg_in_path()
        ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise SystemExit("ffmpeg не найден — mp3 не собрать")
    command = [ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-i", "pipe:0",
               "-codec:a", "libmp3lame", "-b:a", "96k", "-ar", "48000", "-ac", "1",
               "-f", "mp3", "pipe:1"]
    completed = subprocess.run(command, input=wav_bytes, stdout=subprocess.PIPE,
                               stderr=subprocess.PIPE, creationflags=0x08000000)
    if completed.returncode != 0:
        raise SystemExit("ffmpeg вернул код %d: %s"
                         % (completed.returncode,
                            completed.stderr.decode("utf-8", "replace")[-800:]))
    return completed.stdout


def duration_of(path):
    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        return None
    completed = subprocess.run(
        [ffprobe, "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    try:
        return round(float(completed.stdout.strip()), 3)
    except ValueError:
        return None


def make_documents(notes, rows):
    lines = [
        "# Озвучка защитной презентации — %s" % date.today().isoformat(),
        "",
        "Текст — 12 заметок докладчика из `docs/presentation-plan.md`. Заменены только",
        "обозначения для голоса; смысл заметок не менялся. Синтез локальный: Silero",
        "(`baya` — женский, `aidar` — мужской), без интернета и без edge-tts.",
        "",
        "## Файлы",
        "",
        "| Слайд | Женский, с | Мужской, с | Файлы |",
        "|---:|---:|---:|---|",
    ]
    for row in rows:
        lines.append("| %d | %s | %s | `%s`, `%s` |"
                     % (row["slide"], row["duration_f"] or "—",
                        row["duration_m"] or "—", row["file_f"], row["file_m"]))
    lines += [
        "",
        "Аудио лежит в `static/presentation/audio/`. Просмотрщик включает его при",
        "показе слайда; первый клик в странице снимает запрет браузера на автозапуск.",
        "",
        "## Текст заметок после замен",
        "",
        "Ниже — основа, которую получает TTS. Нормализатор дополнительно читает по-русски",
        "`PDF`, `DOCX`, `OCR`, `Ollama` и другие латинские обозначения.",
        "",
    ]
    for number, (note, row) in enumerate(zip(notes, rows), 1):
        lines += [
            "### Слайд %d" % number,
            "",
            speech_text(note),
            "",
            "Файлы: `%s` · `%s`." % (row["file_f"], row["file_m"]),
            "",
        ]
    lines += [
        "## Замены для голоса",
        "",
        "| В заметке | Как читается |",
        "|---|---|",
    ]
    for source, target in REPLACEMENTS:
        if source in " ".join(notes):
            lines.append("| `%s` | %s |" % (source, target))
    lines += [
        "",
        "Двоеточия заменены запятыми, чтобы голос не произносил слово «двоеточие».",
        "",
        "## Как пересобрать",
        "",
        "```bat",
        r"C:\Users\w4000\AppData\Local\Programs\Python\Python312\python.exe tools\build_presentation_audio.py",
        "```",
        "",
        "Нужен интерпретатор, где установлены `torch`, `silero`, `soundfile` (это не",
        "`.venv` проекта). Интернет не нужен.",
        "",
        "## Слайд 11 — 19–20.12.2026",
        "",
        "Заметка слайда 11 обновлялась дважды по решению пользователя. 19.12.2026 — замер",
        "холодного и тёплого запуска выполнен (медиана 6,958 / 4,947 с), пилот не",
        "проводился. 20.12.2026 — ручная разметка завершена: 10 ответов, разметчик один,",
        "ссылка 8 из 9, пункт поддерживает 7 из 9, утверждение без опоры — 2 из 9.",
        "Файлы `slide-11-f.mp3` и `slide-11-m.mp3` перегенерированы из новой заметки",
        "(`--only 11`).",
        "",
    ]
    DOC.write_text("\n".join(lines), encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--only", type=int, default=0)
    parser.add_argument("--voice", choices=("f", "m", "both"), default="both")
    args = parser.parse_args()
    notes = notes_from_plan()
    tts_core = make_tts_engine()
    AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    indexes = [args.only] if args.only else list(range(1, 13))
    voices = [args.voice] if args.voice in ("f", "m") else ["f", "m"]
    rows = []
    lines = ["Проверка озвучки — %s" % date.today().isoformat(), ""]
    for number in indexes:
        note = notes[number - 1]
        text = tts_core.preprocess_text(speech_text(note))
        row = {"slide": number}
        for voice in voices:
            speaker = "baya" if voice == "f" else "aidar"
            started = time.perf_counter()
            wav_bytes = tts_core.TTSEngine(speaker).generate(text)
            if not wav_bytes:
                raise SystemExit("Не озвучен слайд %d, голос %s" % (number, speaker))
            mp3 = wav_to_mp3(tts_core, wav_bytes)
            target = AUDIO_DIR / ("slide-%02d-%s.mp3" % (number, voice))
            target.write_bytes(mp3)
            seconds = round(time.perf_counter() - started, 2)
            duration = duration_of(target)
            row["file_%s" % voice] = target.name
            row["duration_%s" % voice] = duration
            lines.append("%s: %d байт, %.3f с, синтез %.2f с"
                         % (target.name, target.stat().st_size, duration or 0, seconds))
            print("%s: %d байт, %.3f с, синтез %.2f с"
                  % (target.name, target.stat().st_size, duration or 0, seconds),
                  flush=True)
        rows.append(row)
    if args.only:
        return 0
    make_documents(notes, rows)
    EVIDENCE.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("Сохранено:", DOC)
    print("Сохранено:", EVIDENCE)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
