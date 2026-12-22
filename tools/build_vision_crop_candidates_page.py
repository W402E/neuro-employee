# -*- coding: utf-8 -*-
r"""Локальная страница проверки строк-кандидатов эталона photo_06.

Берёт ручной эталон, фото и сохранённые сырые ответы VLM/Tesseract. Для каждой
строки-кандидата делает вырез заново по rect и orientation с запасом 12% (не меньше
8 px), встраивает его в HTML как base64. Новых вызовов модели нет; эталон только
читается. Страница и JSON с пометками остаются локально и в git не коммитятся.

Кандидаты по замеру 21.12.2026: сильные — 14, 16, 17, 18, 19, 28, 31, 32, 33;
частичное чтение — 25, 30. Список можно взять из summary_margin.json, если он есть.

Запуск:
    .venv\Scripts\python.exe tools\build_vision_crop_candidates_page.py
"""
from __future__ import annotations

import argparse
import base64
import html
import io
import json
import math
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
REFERENCE = (ROOT / "tests" / "corpus_local" / "vision-reference-done" /
             "vision-reference-done-photo_06.json")
PHOTO = ROOT / "tests" / "corpus_local" / "Photos-1-001" / "IMG_20261104_192209.jpg"
RUN_DIR = ROOT / "tests" / "corpus_local" / "vision-crops-2026-12-21" / "run"
SUMMARY = ROOT / "tests" / "corpus_local" / "vision-crops-2026-12-21" / "summary_margin.json"
OUTPUT = (ROOT / "tests" / "corpus_local" / "vision-crops-2026-12-21" /
          "кандидаты.html")
MARGIN_FRACTION = 0.12
MIN_MARGIN_PX = 8
STRONG_ROWS = (14, 16, 17, 18, 19, 28, 31, 32, 33)
PARTIAL_ROWS = (25, 30)
VLM_MODEL = "qwen2.5vl:3b"
TITLE = "Кандидаты эталона photo_06 — проверка по вырезам"

CSS = r"""
:root { color-scheme: light; }
* { box-sizing: border-box; }
[hidden] { display: none !important; }
body {
  margin: 0; padding: 18px; background: #f5f7fa; color: #17212b;
  font-family: "Segoe UI", Arial, sans-serif; font-size: 17px; line-height: 1.45;
}
header, main { max-width: 1320px; margin: 0 auto; }
h1 { margin: 0 0 10px; font-size: 29px; }
h2 { margin: 0; font-size: 23px; }
.instructions {
  background: #fff; border: 2px solid #c9d8e8; border-radius: 12px;
  padding: 14px 18px; margin-bottom: 14px;
}
.instructions p { margin: 6px 0; }
.instructions .warn { color: #8a2b00; font-weight: 600; }
.toolbar {
  position: sticky; top: 0; z-index: 20; display: flex; flex-wrap: wrap;
  gap: 12px; align-items: center; padding: 10px 0; background: #f5f7fa;
}
button {
  font: inherit; padding: 9px 14px; border-radius: 9px; border: 2px solid #62788e;
  background: #fff; color: #17212b; cursor: pointer;
}
button.primary { background: #1f5f99; border-color: #1f5f99; color: #fff; font-weight: 600; }
button:hover { filter: brightness(0.96); }
button.correct { border-color: #2e7d32; color: #1f4f22; }
button.error { border-color: #a33b3b; color: #7a1f1f; }
button.correct.active { background: #e4f2e6; border-color: #2e7d32; font-weight: 700; }
button.error.active { background: #fbe9e9; border-color: #a33b3b; font-weight: 700; }
#mark-status { font-weight: 600; }
.candidate-card {
  background: #fff; border: 1px solid #d7e0ea; border-radius: 14px;
  padding: 18px; margin: 0 0 20px; box-shadow: 0 2px 8px rgba(20, 40, 60, 0.06);
}
.candidate-card[data-verdict="correct"] { border-color: #79b47f; }
.candidate-card[data-verdict="error"] { border-color: #d08a8a; }
.candidate-head { display: flex; flex-wrap: wrap; gap: 10px; align-items: center;
  justify-content: space-between; margin-bottom: 8px; }
.badge { display: inline-block; padding: 3px 10px; border-radius: 12px;
  font-size: 14px; font-weight: 600; background: #e8eef5; color: #31475c; }
.badge.strong { background: #fff0d9; color: #7a4a00; }
.badge.partial { background: #e8f1ff; color: #1f4f7a; }
figure { margin: 10px 0 14px; }
figure img { display: block; max-width: 100%; height: auto; border: 1px solid #b9c7d5;
  background: #e9eef4; }
figcaption { margin-top: 4px; color: #4b5b6b; font-size: 14px; }
.answers { margin: 0; display: grid; gap: 7px; }
.answers > div { display: grid; grid-template-columns: 210px 1fr; gap: 10px; }
.answers dt { color: #42566a; font-weight: 600; }
.answers dd { margin: 0; white-space: pre-wrap; overflow-wrap: anywhere; }
.answer-status { color: #68798b; font-size: 14px; }
.verdict-row { display: flex; flex-wrap: wrap; gap: 10px; align-items: center;
  margin-top: 14px; }
.correct-label { display: flex; flex-direction: column; gap: 4px; margin-top: 10px;
  color: #31475c; font-size: 15px; }
.correct-value { width: 100%; padding: 9px; border: 1px solid #9fb0c2; border-radius: 7px;
  font: inherit; background: #fffdf2; color: #17212b; }
.correct-help { color: #5b6c7d; font-size: 14px; }
footer { max-width: 1320px; margin: 0 auto; padding: 10px 0 28px; color: #4b5b6b; }
@media (max-width: 760px) {
  .answers > div { grid-template-columns: 1fr; gap: 2px; }
}
@media print {
  .toolbar, .verdict-row, .correct-label, button { display: none; }
  body { background: #fff; }
}
"""

JS = r"""
(function () {
  'use strict';
  const cards = Array.from(document.querySelectorAll('.candidate-card'));

  function updateStatus() {
    const marked = cards.filter(function (card) {
      return card.dataset.verdict === 'correct' || card.dataset.verdict === 'error';
    }).length;
    const status = document.getElementById('mark-status');
    if (status) status.textContent = 'Помечено: ' + marked + ' из ' + cards.length;
  }

  function setVerdict(card, verdict) {
    if (!card || (verdict !== 'correct' && verdict !== 'error')) return;
    card.dataset.verdict = verdict;
    card.querySelectorAll('button.verdict').forEach(function (button) {
      const active = button.dataset.verdict === verdict;
      button.classList.toggle('active', active);
      button.setAttribute('aria-pressed', active ? 'true' : 'false');
    });
    if (verdict === 'correct') {
      const field = card.querySelector('.correct-value');
      if (field) field.value = '';
    }
    updateStatus();
  }

  function collect() {
    return {
      kind: 'vision-crop-candidates-review',
      photo: 'photo_06',
      savedAt: new Date().toISOString(),
      rows: cards.map(function (card) {
        const input = card.querySelector('.correct-value');
        return {
          row: Number(card.dataset.row),
          group: card.dataset.group,
          field: card.dataset.field,
          reference_value: card.dataset.referenceValue,
          vlm: card.dataset.vlm,
          tesseract: card.dataset.tesseract,
          tesseract_digits: card.dataset.tesseractDigits,
          verdict: card.dataset.verdict || null,
          correct_value: input ? input.value.trim() : '',
          rect: JSON.parse(card.dataset.rect),
          orientation: Number(card.dataset.orientation)
        };
      })
    };
  }

  function download(filename, text, type) {
    const blob = new Blob([text], {type: type});
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = filename;
    document.body.appendChild(link);
    link.click();
    link.remove();
    setTimeout(function () { URL.revokeObjectURL(url); }, 1000);
  }

  document.addEventListener('click', function (event) {
    const button = event.target.closest('button.verdict');
    if (!button) return;
    const card = button.closest('.candidate-card');
    if (!card) return;
    setVerdict(card, button.dataset.verdict || '');
    if (button.dataset.verdict === 'error') {
      const input = card.querySelector('.correct-value');
      if (input) input.focus();
    }
  });

  document.addEventListener('keydown', function (event) {
    if (event.key !== 'Enter' || event.isComposing || event.keyCode === 229) return;
    const input = event.target.closest('input.correct-value');
    if (!input || !input.value.trim()) return;
    const card = input.closest('.candidate-card');
    if (!card) return;
    event.preventDefault();
    setVerdict(card, 'error');
  });

  const save = document.getElementById('save-json');
  if (save) save.addEventListener('click', function () {
    download('vision-crop-candidates-review.json',
      JSON.stringify(collect(), null, 2) + '\n', 'application/json;charset=utf-8');
  });

  updateStatus();
})();
"""


def _read_json(path):
    path = Path(path)
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def _format_rows(values):
    return [int(value) for value in values if str(value).strip()]


def candidate_groups(summary_path=SUMMARY):
    """Сильные и частичные строки; при отсутствии сводки — утверждённый список."""
    data = _read_json(summary_path)
    if not data:
        return list(STRONG_ROWS), list(PARTIAL_ROWS)
    questions = data.get("questions") or {}
    strong = _format_rows(questions.get("vlm_no_overlap") or [])
    partial = []
    for item in data.get("row_records") or []:
        expected = int(item.get("expected_count") or 0)
        matched = int((item.get("vlm") or {}).get("matched") or 0)
        if expected and 0 < matched < expected:
            partial.append(int(item.get("row")))
    if not strong and not partial:
        return list(STRONG_ROWS), list(PARTIAL_ROWS)
    return strong, partial


def candidate_rows(strong=None, partial=None, summary_path=SUMMARY):
    default_strong, default_partial = candidate_groups(summary_path)
    strong = default_strong if strong is None else _format_rows(strong)
    partial = default_partial if partial is None else _format_rows(partial)
    pairs = []
    seen = set()
    for number in strong:
        if number not in seen:
            pairs.append((number, "strong"))
            seen.add(number)
    for number in partial:
        if number not in seen:
            pairs.append((number, "partial"))
            seen.add(number)
    return pairs


def rect_to_display(rect, orientation):
    """rect исходного фото → координаты на повёрнутом (читаемом) фото."""
    angle = int(orientation or 0) % 360
    x, y, w, h = (float(rect[key]) for key in ("x", "y", "w", "h"))
    if angle == 90:
        return {"x": y, "y": 1 - (x + w), "w": h, "h": w}
    if angle == 180:
        return {"x": 1 - (x + w), "y": 1 - (y + h), "w": w, "h": h}
    if angle == 270:
        return {"x": 1 - (y + h), "y": x, "w": h, "h": w}
    if angle != 0:
        raise ValueError("orientation должна быть 0, 90, 180 или 270")
    return {"x": x, "y": y, "w": w, "h": h}


def crop_box(rect, orientation, width, height, margin=MARGIN_FRACTION):
    display = rect_to_display(rect, orientation)
    x0 = display["x"] * width
    y0 = display["y"] * height
    x1 = (display["x"] + display["w"]) * width
    y1 = (display["y"] + display["h"]) * height
    pad_x = max(display["w"] * width * margin, MIN_MARGIN_PX) if margin else 0
    pad_y = max(display["h"] * height * margin, MIN_MARGIN_PX) if margin else 0
    return (max(0, int(math.floor(x0 - pad_x))),
            max(0, int(math.floor(y0 - pad_y))),
            min(width, int(math.ceil(x1 + pad_x))),
            min(height, int(math.ceil(y1 + pad_y))))


def _oriented(source, angle):
    if not int(angle or 0) % 360:
        return source.copy()
    return source.rotate(-(int(angle) % 360), expand=True)


def crop_data_uri(oriented, row, margin):
    angle = int(row.get("orientation") or 0) % 360
    box = crop_box(row["rect"], angle, oriented.width, oriented.height, margin)
    crop = oriented.crop(box)
    buffer = io.BytesIO()
    crop.save(buffer, format="PNG")
    encoded = base64.b64encode(buffer.getvalue()).decode("ascii")
    return "data:image/png;base64," + encoded, crop.size


def _raw_answer(run_dir, prefix, row):
    path = Path(run_dir) / ("%s_margin_row_%02d.json" % (prefix, row))
    if not path.exists():
        return {"present": False, "status": "missing", "text": "", "model": "",
                "error": "файл не найден"}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:      # noqa: BLE001 — локальный страницы не должны падать
        return {"present": False, "status": "error", "text": "", "model": "",
                "error": "JSON не прочитан"}
    return {
        "present": True,
        "status": str(data.get("status") or "ok"),
        "text": str(data.get("text") or ""),
        "model": str(data.get("model") or ""),
        "error": data.get("error"),
    }


def _answer_text(answer):
    if not answer.get("present"):
        error = answer.get("error") or "причина неизвестна"
        return "нет сохранённого ответа (%s)" % error
    text = answer.get("text") or ""
    if text.strip():
        return text
    status = answer.get("status") or ""
    return "пусто" + (" (статус: %s)" % status if status and status != "ok" else "")


def _card_html(number, group, row, crop_uri, crop_size, vlm, tess, tess_digits):
    field = str(row.get("field") or "—")
    reference = str(row.get("value") or "—")
    group_label = "сильный кандидат" if group == "strong" else "частичное чтение"
    return """
<article class="candidate-card" data-row="{number}" data-group="{group}"
         data-field="{field_attr}" data-reference-value="{reference_attr}"
         data-vlm="{vlm_attr}" data-tesseract="{tess_attr}"
         data-tesseract-digits="{tess_digits_attr}"
         data-rect="{rect_attr}" data-orientation="{orientation}">
  <div class="candidate-head">
    <h2>Строка {number}</h2>
    <span class="badge {group}">{group_label}</span>
  </div>
  <figure>
    <img src="{crop_uri}" alt="Вырез строки {number} из photo_06">
    <figcaption>Вырез из фото по rect; поворот {orientation}°; запас 12%, минимум 8 px.
      Размер выреза: {crop_w}×{crop_h} px.</figcaption>
  </figure>
  <dl class="answers">
    <div><dt>Поле</dt><dd>{field}</dd></div>
    <div><dt>Эталон (вписал человек)</dt><dd>{reference}</dd></div>
    <div><dt>VLM {vlm_model}</dt><dd>{vlm_text}</dd></div>
    <div><dt>Tesseract PSM 6</dt><dd>{tess_text}</dd></div>
    <div><dt>Tesseract цифры (PSM 7)</dt><dd>{tess_digits_text}</dd></div>
  </dl>
  <div class="verdict-row">
    <button type="button" class="verdict correct" data-verdict="correct"
            aria-pressed="false">Эталон верно</button>
    <button type="button" class="verdict error" data-verdict="error"
            aria-pressed="false">Ошибка</button>
  </div>
  <label class="correct-label">Правильное значение
    <input class="correct-value" type="text" autocomplete="off" spellcheck="false"
           placeholder="если эталон ошибся">
  </label>
  <div class="correct-help">Enter в непустом поле = «Ошибка»; эталон не меняется.</div>
</article>""".format(
        number=number, group=group, group_label=group_label,
        field=html.escape(field), reference=html.escape(reference),
        field_attr=html.escape(field, quote=True),
        reference_attr=html.escape(reference, quote=True),
        vlm_attr=html.escape(_answer_text(vlm), quote=True),
        tess_attr=html.escape(_answer_text(tess), quote=True),
        tess_digits_attr=html.escape(_answer_text(tess_digits), quote=True),
        rect_attr=html.escape(json.dumps(row["rect"], separators=(",", ":")), quote=True),
        orientation=int(row.get("orientation") or 0) % 360,
        crop_uri=crop_uri, crop_w=crop_size[0], crop_h=crop_size[1],
        vlm_model=html.escape(VLM_MODEL),
        vlm_text=html.escape(_answer_text(vlm)),
        tess_text=html.escape(_answer_text(tess)),
        tess_digits_text=html.escape(_answer_text(tess_digits)))


def build(output=OUTPUT, reference=REFERENCE, photo=PHOTO, run_dir=RUN_DIR,
          summary=SUMMARY, margin=MARGIN_FRACTION, strong=None, partial=None):
    reference_path = Path(reference)
    if not reference_path.exists():
        raise FileNotFoundError("нет эталона: %s" % reference_path)
    rows = json.loads(reference_path.read_text(encoding="utf-8"))
    pairs = candidate_rows(strong=strong, partial=partial, summary_path=summary)
    if not pairs:
        raise ValueError("список кандидатов пуст")
    with Image.open(photo) as source:
        source = source.convert("RGB")
        oriented = {}
        cards = []
        for number, group in pairs:
            if number < 1 or number > len(rows):
                raise ValueError("нет строки %d в эталоне" % number)
            row = rows[number - 1]
            if "rect" not in row:
                raise ValueError("у строки %d нет rect" % number)
            angle = int(row.get("orientation") or 0) % 360
            if angle not in oriented:
                oriented[angle] = _oriented(source, angle)
            crop_uri, crop_size = crop_data_uri(oriented[angle], row, margin)
            vlm = _raw_answer(run_dir, "vlm", number)
            tess = _raw_answer(run_dir, "tess", number)
            tess_digits = _raw_answer(run_dir, "tess_digits", number)
            cards.append(_card_html(number, group, row, crop_uri, crop_size,
                                    vlm, tess, tess_digits))
        strong_count = sum(1 for _, group in pairs if group == "strong")
        partial_count = len(pairs) - strong_count
        document = """<!doctype html>
<html lang="ru">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<style>{css}</style>
</head>
<body>
<header>
  <h1>{title}</h1>
  <div class="instructions">
    <p><b>Что это.</b> Строки эталона photo_06, где VLM по вырезу не совпал с ручной
       разметкой. Сильных кандидатов — {strong_count}, частичного чтения — {partial_count}.</p>
    <p>Вырез сделан заново из фото по rect; поворот — из orientation; запас вокруг
       рамки 12%, минимум 8 px. Ответы VLM и Tesseract взяты из сохранённых сырых
       файлов: новых вызовов модели нет.</p>
    <p><b>Проверка.</b> Нажмите «Эталон верно» или «Ошибка». При ошибке впишите
       правильное значение; Enter в непустом поле тоже ставит «Ошибка». Эталон
       автоматически не правится. Кнопка «Сохранить JSON» скачивает пометки в Downloads.</p>
    <p class="warn">Страница локальная: значения и вырезы не коммитить. Внешних ссылок нет.</p>
  </div>
  <div class="toolbar">
    <button type="button" id="save-json" class="primary">Сохранить JSON</button>
    <span id="mark-status">Помечено: 0 из {total}</span>
  </div>
</header>
<main>{cards}</main>
<footer>Эталон: {reference}. Фото: {photo}. Вырезы и сырые ответы — в tests/corpus_local.</footer>
<script>{js}</script>
</body>
</html>
""".format(title=html.escape(TITLE), css=CSS, cards="\n".join(cards),
           strong_count=strong_count, partial_count=partial_count,
           total=len(pairs), reference=html.escape(str(reference_path)),
           photo=html.escape(str(photo)), js=JS)
    target = Path(output)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(document, encoding="utf-8")
    return target


def _row_list(text):
    return [int(part.strip()) for part in str(text).split(",") if part.strip()]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", default=str(OUTPUT))
    parser.add_argument("--reference", default=str(REFERENCE))
    parser.add_argument("--photo", default=str(PHOTO))
    parser.add_argument("--run-dir", default=str(RUN_DIR))
    parser.add_argument("--summary", default=str(SUMMARY))
    parser.add_argument("--margin", type=float, default=MARGIN_FRACTION)
    parser.add_argument("--strong", default="", help="номера сильных строк через запятую")
    parser.add_argument("--partial", default="", help="номера частичных строк через запятую")
    args = parser.parse_args()
    target = build(
        output=args.output, reference=args.reference, photo=args.photo,
        run_dir=args.run_dir, summary=args.summary, margin=args.margin,
        strong=_row_list(args.strong) if args.strong else None,
        partial=_row_list(args.partial) if args.partial else None,
    )
    print("страница: %s" % target)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
