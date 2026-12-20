# -*- coding: utf-8 -*-
"""Визуальная форма эталона: локальные фото, поле, значение, JSON и CSV.

HTML самодостаточный: фото встроены как base64 data URI, внешних ссылок нет.
Ответы VLM и Tesseract в форму не попадают — эталон заполняет человек.
"""
from __future__ import annotations

import argparse
import base64
import html
import io
from pathlib import Path

from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parents[1]
TARGET = ROOT / "docs" / "metrics" / "vision-reference-form.html"
PHOTOS_DIR = ROOT / "tests" / "corpus_local" / "Photos-1-001"
PHOTO_NUMBERS = (2, 3, 4, 5, 6)
ROWS_PER_PHOTO = 10
MAX_WIDTH = 1400
IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}
TITLE = "Эталон рукописных цифр — 5 фото"

CSS = """
:root { color-scheme: light; }
* { box-sizing: border-box; }
body {
  margin: 0; padding: 18px; background: #f5f7fa; color: #17212b;
  font-family: "Segoe UI", Arial, sans-serif; font-size: 18px; line-height: 1.45;
}
main, header, footer { max-width: 1500px; margin: 0 auto; }
h1 { margin: 0 0 10px; font-size: 30px; }
h2 { margin: 0 0 10px; font-size: 24px; }
.instructions {
  background: #ffffff; border: 2px solid #c9d8e8; border-radius: 12px;
  padding: 14px 18px; margin-bottom: 16px;
}
.instructions p { margin: 6px 0; }
.instructions .warn { color: #8a2b00; font-weight: 600; }
.toolbar {
  position: sticky; top: 0; z-index: 5; display: flex; flex-wrap: wrap;
  gap: 12px; align-items: center; padding: 10px 0; background: #f5f7fa;
}
button {
  font: inherit; padding: 10px 16px; border-radius: 9px; border: 2px solid #62788e;
  background: #ffffff; color: #17212b; cursor: pointer;
}
button.primary { background: #1f5f99; border-color: #1f5f99; color: #ffffff; }
button:hover { filter: brightness(0.96); }
#status { font-weight: 600; }
.photo-card {
  background: #ffffff; border: 1px solid #d7e0ea; border-radius: 14px;
  padding: 18px; margin: 18px 0 26px; box-shadow: 0 2px 8px rgba(20, 40, 60, 0.06);
}
figure { margin: 0 0 14px; }
img { display: block; width: 100%; height: auto; border: 1px solid #c9d2dc; }
.table-wrap { overflow-x: auto; }
table { width: 100%; border-collapse: collapse; min-width: 760px; }
th, td { border: 1px solid #bfc9d4; padding: 5px; }
th { background: #eaf1f8; text-align: left; }
td:first-child { width: 34%; }
td:nth-child(2) { width: 28%; }
td:nth-child(3) { width: 38%; }
input {
  width: 100%; padding: 8px; border: 1px solid #9fb0c2; border-radius: 6px;
  font: inherit; color: #17212b; background: #fffdf2;
}
.photo-actions { margin-top: 12px; display: flex; gap: 12px; align-items: center; }
footer { padding: 10px 0 28px; color: #4b5b6b; }
@media print { .toolbar, .photo-actions, button { display: none; } body { background: #fff; } }
"""

JS = """
(function () {
  function emptyRow() {
    const tr = document.createElement('tr');
    for (const name of ['field', 'value', 'note']) {
      const td = document.createElement('td');
      const input = document.createElement('input');
      input.type = 'text';
      input.className = name;
      input.autocomplete = 'off';
      input.spellcheck = false;
      input.placeholder = name === 'field' ? 'поле' : (name === 'value' ? 'значение' : '');
      input.setAttribute('aria-label',
        name === 'field' ? 'Поле' : (name === 'value' ? 'Значение' : 'Примечание'));
      td.appendChild(input);
      tr.appendChild(td);
    }
    return tr;
  }

  function rows() {
    const out = [];
    document.querySelectorAll('section.photo-card').forEach(function (section) {
      const photo = section.dataset.photo;
      section.querySelectorAll('tbody tr').forEach(function (tr) {
        const field = tr.querySelector('.field').value.trim();
        const value = tr.querySelector('.value').value.trim();
        const note = tr.querySelector('.note').value.trim();
        if (!field && !value && !note) return;
        out.push({photo: photo, field: field, value: value, note: note});
      });
    });
    return out;
  }

  function updateStatus() {
    const count = rows().length;
    const node = document.getElementById('status');
    if (node) node.textContent = 'Заполнено строк: ' + count;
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

  function csvCell(value) {
    return '"' + String(value).replace(/"/g, '""') + '"';
  }

  document.addEventListener('click', function (event) {
    const button = event.target.closest('button.add-row');
    if (!button) return;
    const section = button.closest('section.photo-card');
    const body = section.querySelector('tbody');
    body.appendChild(emptyRow());
    updateStatus();
    const inputs = body.querySelectorAll('tr:last-child input');
    if (inputs.length) inputs[0].focus();
  });

  document.addEventListener('input', updateStatus);

  const saveJson = document.getElementById('save-json');
  if (saveJson) saveJson.addEventListener('click', function () {
    download('vision-reference-filled.json', JSON.stringify(rows(), null, 2) + '\\n',
      'application/json;charset=utf-8');
  });

  const saveCsv = document.getElementById('save-csv');
  if (saveCsv) saveCsv.addEventListener('click', function () {
    const lines = ['photo,field,value,note'];
    rows().forEach(function (item) {
      lines.push([item.photo, item.field, item.value, item.note].map(csvCell).join(','));
    });
    download('vision-reference-filled.csv', '\\ufeff' + lines.join('\\r\\n') + '\\r\\n',
      'text/csv;charset=utf-8');
  });

  updateStatus();
})();
"""


def photo_files(photos_dir=PHOTOS_DIR, numbers=PHOTO_NUMBERS):
    """Сопоставление как в этапе 0: sorted(файлы)[номер - 1]."""
    directory = Path(photos_dir)
    files = sorted(path for path in directory.iterdir()
                   if path.is_file() and path.suffix.lower() in IMAGE_SUFFIXES)
    if not files:
        raise FileNotFoundError("нет изображений в %s" % directory)
    found = []
    for number in numbers:
        if number < 1 or number > len(files):
            raise FileNotFoundError("нет фото № %d в %s" % (number, directory))
        found.append(("photo_%02d" % number, files[number - 1]))
    return found


def image_data_uri(path, max_width=MAX_WIDTH):
    """Уменьшенная копия JPEG в base64; не шире max_width, без апскейла."""
    with Image.open(path) as source:
        image = ImageOps.exif_transpose(source).convert("RGB")
    image.thumbnail((max_width, max_width * 2), Image.Resampling.LANCZOS)
    buffer = io.BytesIO()
    image.save(buffer, format="JPEG", quality=85, optimize=True)
    encoded = base64.b64encode(buffer.getvalue()).decode("ascii")
    return "data:image/jpeg;base64," + encoded


def _row_html(photo, index):
    labels = (("field", "Поле"), ("value", "Значение"), ("note", "Примечание"))
    cells = []
    for name, label in labels:
        aria = "%s, %s, строка %d" % (label, photo, index)
        cells.append(
            '<td><input class="%s" type="text" autocomplete="off" spellcheck="false" '
            'aria-label="%s" placeholder="%s"></td>' % (
                name, html.escape(aria, quote=True),
                "поле" if name == "field" else ("значение" if name == "value" else "")))
    return "<tr>" + "".join(cells) + "</tr>"


def _section_html(photo, image_uri, rows_per_photo):
    rows = "".join(_row_html(photo, index) for index in range(1, rows_per_photo + 1))
    return """
<section class="photo-card" id="{photo}" data-photo="{photo}">
  <h2>{photo}</h2>
  <figure><img src="{src}" alt="Фото {photo} для ручного эталона"></figure>
  <div class="table-wrap">
    <table>
      <thead><tr><th>Поле</th><th>Значение</th><th>Примечание</th></tr></thead>
      <tbody>{rows}</tbody>
    </table>
  </div>
  <div class="photo-actions">
    <button type="button" class="add-row">+ строка</button>
  </div>
</section>""".format(photo=html.escape(photo, quote=True), src=image_uri, rows=rows)


def build(output=TARGET, photos=None, photos_dir=PHOTOS_DIR, numbers=PHOTO_NUMBERS,
          rows_per_photo=ROWS_PER_PHOTO, max_width=MAX_WIDTH):
    """Собрать локальный HTML. photos — список (id, путь) для тестов."""
    entries = list(photos) if photos is not None else photo_files(photos_dir, numbers)
    sections = [_section_html(photo, image_data_uri(path, max_width=max_width),
                              rows_per_photo) for photo, path in entries]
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
    <p><b>Смотрите фото и вписывайте цифры так, как видите.</b> Одна строка — одно поле
       или одно число. Если в поле несколько чисел — заведите для них отдельные строки.</p>
    <p>Если не читается — напишите <b>«не видно»</b>.</p>
    <p class="warn">ПДн не вписывайте: ФИО, адрес, телефон, паспорт, длинный номер.</p>
    <p>Ответы VLM и Tesseract здесь не показываются: эталон независимый.
       Фото встроены в файл, интернет не нужен.</p>
  </div>
  <div class="toolbar">
    <button type="button" id="save-json" class="primary">Сохранить JSON</button>
    <button type="button" id="save-csv">Скачать CSV</button>
    <span id="status">Заполнено строк: 0</span>
  </div>
</header>
<main>{sections}</main>
<footer>Локальный файл. Заполненный JSON и CSV в git не коммитить.</footer>
<script>{js}</script>
</body>
</html>
""".format(title=html.escape(TITLE), css=CSS, sections="\n".join(sections), js=JS)
    target = Path(output)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(document, encoding="utf-8")
    return target


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", default=str(TARGET), help="куда сохранить HTML")
    parser.add_argument("--photos-dir", default=str(PHOTOS_DIR))
    parser.add_argument("--max-width", type=int, default=MAX_WIDTH)
    args = parser.parse_args()
    target = build(output=args.output, photos_dir=args.photos_dir, max_width=args.max_width)
    print(target)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
