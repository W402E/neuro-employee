# -*- coding: utf-8 -*-
"""Визуальная форма эталона v4: поворот, рамка-поле и плавающая панель разметки.

HTML самодостаточный: фото встроены как base64 data URI, внешних ссылок нет.
Ответы VLM и Tesseract в форму не попадают — эталон заполняет человек.

Координаты рамки (rect) — доли ИСХОДНОГО (неповёрнутого) фото. orientation —
поворот по часовой стрелке (0/90/180/270), который пользователь выбрал для чтения.
На экране рамка пересчитывается по orientation; при сохранении — обратно.
Панель разметки sticky, хранит ввод и показывает две последние строки.
"""
from __future__ import annotations

import argparse
import base64
import html
import io
import json
from pathlib import Path

from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parents[1]
TARGET = ROOT / "docs" / "metrics" / "vision-reference-form.html"
PHOTOS_DIR = ROOT / "tests" / "corpus_local" / "Photos-1-001"
PHOTO_NUMBERS = (2, 3, 4, 5, 6)
INITIAL_ROWS = 0
MAX_WIDTH = 1400
IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}
TITLE = "Эталон полей и цифр — 5 фото (v4)"
DEFAULT_RECT = {"x": 0.05, "y": 0.05, "w": 0.35, "h": 0.15}
CORNERS = ("nw", "ne", "sw", "se")

CSS = """
:root { color-scheme: light; }
* { box-sizing: border-box; }
[hidden] { display: none !important; }
.notice { padding: 9px 14px; margin: 8px 0; border-radius: 9px; border-left: 4px solid #2e7d32;
  background: #eef8ef; color: #1f4f22; }
.notice.warn { border-left-color: #b86b00; background: #fff4e6; color: #6b3c00; }
.notice:empty { display: none; }
.save-state { color: #42566a; font-size: 15px; }
.sheet-status { display: inline-block; padding: 2px 9px; border-radius: 10px;
  background: #e8eef5; color: #31475c; font-size: 14px; font-weight: 600; }
.photo-card.done .sheet-status { background: #e4f2e6; color: #245b2b; }
.photo-card.done input { background: #f1f4f7; color: #566575; }
.save-help { margin: 8px 0 0; color: #4b5b6b; font-size: 14px; }
.annot-panel {
  position: sticky; top: 64px; z-index: 30; margin: 0 0 10px; padding: 10px 12px;
  background: rgba(255, 255, 255, 0.98); border: 2px solid #a9c1d9; border-radius: 12px;
  box-shadow: 0 4px 14px rgba(20, 40, 60, 0.18);
}
.panel-title { display: flex; flex-wrap: wrap; gap: 8px; align-items: baseline;
  margin-bottom: 6px; font-size: 15px; color: #31475c; }
.panel-frame { font: 13px Consolas, monospace; color: #4b5b6b; }
.panel-row { display: flex; flex-wrap: wrap; gap: 8px; align-items: flex-end; }
.panel-row label { display: flex; flex-direction: column; gap: 3px; flex: 1 1 150px;
  color: #31475c; font-size: 14px; }
.panel-row label.panel-value-wrap { flex: 1.4 1 200px; }
.panel-row input { width: 100%; padding: 7px; }
.panel-row button { white-space: nowrap; }
.panel-add { background: #1f5f99; border-color: #1f5f99; color: #ffffff; font-weight: 600; }
.panel-undo { border-color: #b06565; color: #7a1f1f; }
.panel-recent { display: flex; flex-wrap: wrap; gap: 6px; align-items: center;
  margin-top: 8px; font-size: 14px; color: #31475c; }
.recent-label { font-weight: 600; }
.recent-item { background: #f1f5f9; border: 1px solid #d7e0ea; border-radius: 8px;
  padding: 2px 8px; }
.recent-empty { color: #6b7b8c; }
button:disabled { opacity: 0.55; cursor: not-allowed; }
body {
  margin: 0; padding: 18px; background: #f5f7fa; color: #17212b;
  font-family: "Segoe UI", Arial, sans-serif; font-size: 18px; line-height: 1.45;
}
main, header, footer { max-width: 1500px; margin: 0 auto; }
h1 { margin: 0 0 10px; font-size: 30px; }
h2 { margin: 0; font-size: 24px; }
.instructions {
  background: #ffffff; border: 2px solid #c9d8e8; border-radius: 12px;
  padding: 14px 18px; margin-bottom: 16px;
}
.instructions p { margin: 6px 0; }
.instructions .warn { color: #8a2b00; font-weight: 600; }
.toolbar {
  position: sticky; top: 0; z-index: 20; display: flex; flex-wrap: wrap;
  gap: 12px; align-items: center; padding: 10px 0; background: #f5f7fa;
}
button {
  font: inherit; padding: 9px 14px; border-radius: 9px; border: 2px solid #62788e;
  background: #ffffff; color: #17212b; cursor: pointer;
}
button.primary { background: #1f5f99; border-color: #1f5f99; color: #ffffff; }
button:hover { filter: brightness(0.96); }
button.delete-row { border-color: #b06565; color: #7a1f1f; padding: 5px 9px; font-size: 15px; }
#status { font-weight: 600; }
.photo-card {
  background: #ffffff; border: 1px solid #d7e0ea; border-radius: 14px;
  padding: 18px; margin: 18px 0 26px; box-shadow: 0 2px 8px rgba(20, 40, 60, 0.06);
}
.photo-head { display: flex; flex-wrap: wrap; gap: 12px; align-items: center;
  justify-content: space-between; margin-bottom: 10px; }
.photo-tools { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }
.orientation-label { font-weight: 600; color: #31475c; }
.image-stage { position: relative; width: 100%; background: #e9eef4; overflow: hidden; }
.photo-canvas { display: block; width: 100%; height: auto; }
.photo-source { display: none; }
.overlay { position: absolute; inset: 0; width: 100%; height: 100%; touch-action: none; }
.overlay .row-frame { fill: rgba(192, 106, 0, 0.04); stroke: #c06a00; stroke-width: 2;
  stroke-dasharray: 8 5; vector-effect: non-scaling-stroke; pointer-events: none; }
.overlay .draft-frame { fill: rgba(31, 95, 153, 0.12); stroke: #1f5f99; stroke-width: 3;
  vector-effect: non-scaling-stroke; pointer-events: all; cursor: move; }
.overlay .draft-frame:hover { fill: rgba(31, 95, 153, 0.18); }
.overlay .handle, .overlay .move-handle { pointer-events: all; }
.overlay .handle text, .overlay .move-handle text {
  font-family: "Segoe UI", Arial, sans-serif; user-select: none;
}
.overlay .handle { cursor: nwse-resize; }
.overlay .handle[data-handle="ne"], .overlay .handle[data-handle="sw"] { cursor: nesw-resize; }
.overlay .move-handle { cursor: move; }
.frame-tools { margin: 10px 0 12px; display: flex; flex-wrap: wrap; gap: 10px; align-items: center; }
.hint { color: #455668; font-size: 15px; }
.table-wrap { overflow-x: auto; }
table { width: 100%; border-collapse: collapse; min-width: 980px; }
th, td { border: 1px solid #bfc9d4; padding: 5px; vertical-align: top; }
th { background: #eaf1f8; text-align: left; }
td:nth-child(1) { width: 24%; }
td:nth-child(2) { width: 30%; }
td:nth-child(3) { width: 22%; }
td:nth-child(4) { width: 16%; }
td:nth-child(5) { width: 8%; }
input {
  width: 100%; padding: 8px; border: 1px solid #9fb0c2; border-radius: 6px;
  font: inherit; color: #17212b; background: #fffdf2;
}
.rect-text { display: block; font: 13px Consolas, monospace; color: #31475c;
  overflow-wrap: anywhere; }
.photo-actions { margin-top: 12px; display: flex; gap: 12px; align-items: center; }
footer { padding: 10px 0 28px; color: #4b5b6b; }
@media print {
  .toolbar, .photo-actions, .frame-tools, .photo-tools, .annot-panel,
  .delete-row, button { display: none; }
  body { background: #fff; }
}
"""

JS = r"""
(function () {
  const DEFAULT_RECT = {x: 0.05, y: 0.05, w: 0.35, h: 0.15};
  const MIN_SIZE = 0.005;
  const HANDLE_RADIUS = 7;
  const STORAGE_KEY = 'vision-reference-form-v3';
  const PROGRESS_FILE = 'vision-reference-progress.json';
  const DONE_PREFIX = 'vision-reference-done-';
  let drag = null;
  let dirty = false;
  let autosaveTimer = null;

  function clamp(value, low, high) {
    return Math.max(low, Math.min(high, value));
  }

  function toDisplay(rect, orientation) {
    const x = rect.x, y = rect.y, w = rect.w, h = rect.h;
    if (orientation === 90) return {x: y, y: 1 - (x + w), w: h, h: w};
    if (orientation === 180) return {x: 1 - (x + w), y: 1 - (y + h), w: w, h: h};
    if (orientation === 270) return {x: 1 - (y + h), y: x, w: h, h: w};
    return {x: x, y: y, w: w, h: h};
  }

  function fromDisplay(rect, orientation) {
    const x = rect.x, y = rect.y, w = rect.w, h = rect.h;
    if (orientation === 90) return {x: 1 - (y + h), y: x, w: h, h: w};
    if (orientation === 180) return {x: 1 - (x + w), y: 1 - (y + h), w: w, h: h};
    if (orientation === 270) return {x: y, y: 1 - (x + w), w: h, h: w};
    return {x: x, y: y, w: w, h: h};
  }

  function roundRect(rect) {
    return {
      x: Number(rect.x.toFixed(4)), y: Number(rect.y.toFixed(4)),
      w: Number(rect.w.toFixed(4)), h: Number(rect.h.toFixed(4))
    };
  }

  function formatRect(rect) {
    if (!rect) return '—';
    return 'x=' + rect.x.toFixed(4) + '; y=' + rect.y.toFixed(4) +
      '; w=' + rect.w.toFixed(4) + '; h=' + rect.h.toFixed(4);
  }

  function sectionRows(section, includeEmpty) {
    const orientation = Number(section.dataset.orientation || 0);
    const out = [];
    section.querySelectorAll('tbody tr').forEach(function (row) {
      const field = row.querySelector('.field').value.trim();
      const value = row.querySelector('.value').value.trim();
      const note = row.querySelector('.note').value.trim();
      if (!includeEmpty && !field && !value && !note) return;
      out.push({
        photo: section.dataset.photo,
        field: field,
        value: value,
        note: note,
        rect: roundRect(row._rect || section._draft || DEFAULT_RECT),
        orientation: orientation
      });
    });
    return out;
  }

  function fixedRows(section) {
    return Array.from(section.querySelectorAll('tbody tr')).filter(function (row) {
      return row.querySelector('.field').value.trim() ||
        row.querySelector('.value').value.trim() ||
        row.querySelector('.note').value.trim();
    });
  }

  function panelValues(section) {
    return {
      field: section.querySelector('.panel-field').value.trim(),
      value: section.querySelector('.panel-value').value.trim(),
      note: section.querySelector('.panel-note').value.trim()
    };
  }

  function updatePanel(section) {
    const recent = section.querySelector('.panel-recent');
    if (!recent) return;
    recent.textContent = '';
    const label = document.createElement('span');
    label.className = 'recent-label';
    label.textContent = 'Две последние строки:';
    recent.appendChild(label);
    const rows = fixedRows(section).slice(-2);
    if (!rows.length) {
      const empty = document.createElement('span');
      empty.className = 'recent-empty';
      empty.textContent = 'пока нет';
      recent.appendChild(empty);
      return;
    }
    rows.forEach(function (row) {
      const item = document.createElement('span');
      item.className = 'recent-item';
      const field = row.querySelector('.field').value.trim() || '—';
      const value = row.querySelector('.value').value.trim() || '—';
      item.textContent = field + ' — ' + value;
      recent.appendChild(item);
    });
  }

  function panelAdd(section) {
    const values = panelValues(section);
    if (!values.field && !values.value && !values.note) {
      notify('Впишите значение для текущей рамки.', 'warn');
      section.querySelector('.panel-value').focus();
      return;
    }
    const row = makeRow(section, {
      field: values.field, value: values.value, note: values.note,
      rect: section._draft || DEFAULT_RECT
    });
    section.querySelector('tbody').appendChild(row);
    section.querySelector('.panel-value').value = '';
    section.querySelector('.panel-note').value = '';
    renderOverlay(section);
    updateStatus();
    updatePanel(section);
    scheduleAutosave();
    section.querySelector('.panel-value').focus();
  }

  function panelUndo(section) {
    const rows = fixedRows(section);
    if (!rows.length) {
      notify('Отменять нечего: строк ещё нет.', 'warn');
      return;
    }
    const row = rows[rows.length - 1];
    const state = {
      field: row.querySelector('.field').value,
      value: row.querySelector('.value').value,
      note: row.querySelector('.note').value,
      rect: row._rect || section._draft || DEFAULT_RECT
    };
    row.remove();
    section._draft = Object.assign({}, state.rect);
    section.querySelector('.panel-field').value = state.field;
    section.querySelector('.panel-value').value = state.value;
    section.querySelector('.panel-note').value = state.note;
    renderOverlay(section);
    updateStatus();
    updatePanel(section);
    scheduleAutosave();
    section.querySelector('.panel-value').focus();
  }

  function sectionState(section) {
    const status = section.dataset.status === 'done' ? 'done' : 'in_progress';
    return {
      orientation: Number(section.dataset.orientation || 0),
      draft: roundRect(section._draft || DEFAULT_RECT),
      status: status,
      doneAt: section.dataset.doneAt || '',
      panel: panelValues(section),
      rows: sectionRows(section, true)
    };
  }

  function progressState() {
    const sheets = {};
    document.querySelectorAll('section.photo-card').forEach(function (section) {
      sheets[section.dataset.photo] = sectionState(section);
    });
    return {
      version: 4,
      kind: 'vision-reference-progress',
      savedAt: new Date().toISOString(),
      sheets: sheets
    };
  }

  function updateSaveState(text) {
    const node = document.getElementById('save-state');
    if (node) node.textContent = text;
  }

  function notify(text, kind) {
    const node = document.getElementById('notice');
    if (!node) return;
    node.textContent = text;
    node.className = 'notice' + (kind === 'warn' ? ' warn' : '');
    node.hidden = !text;
  }

  function saveLocal() {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(progressState()));
      dirty = false;
      updateSaveState('Сохранено в браузере: ' + new Date().toLocaleTimeString());
      return true;
    } catch (error) {
      dirty = true;
      updateSaveState('Автосохранение в браузере недоступно. Нажмите «Сохранить» на листе.');
      return false;
    }
  }

  function scheduleAutosave() {
    dirty = true;
    if (autosaveTimer) clearTimeout(autosaveTimer);
    autosaveTimer = setTimeout(function () {
      autosaveTimer = null;
      saveLocal();
    }, 250);
  }

  function flushAutosave() {
    if (autosaveTimer) {
      clearTimeout(autosaveTimer);
      autosaveTimer = null;
    }
    if (dirty) saveLocal();
  }

  function downloadProgress() {
    download(PROGRESS_FILE, JSON.stringify(progressState(), null, 2) + '\n',
      'application/json;charset=utf-8');
  }

  function doneRows(section) {
    const date = section.dataset.doneAt || new Date().toISOString();
    return sectionRows(section, false).map(function (row) {
      return {
        photo: row.photo,
        field: row.field,
        value: row.value,
        note: row.note,
        rect: row.rect,
        orientation: row.orientation,
        status: 'done',
        date: date
      };
    });
  }

  function downloadDone(section) {
    const name = DONE_PREFIX + section.dataset.photo + '.json';
    download(name, JSON.stringify(doneRows(section), null, 2) + '\n',
      'application/json;charset=utf-8');
  }

  function applyStatus(section, done) {
    section.dataset.status = done ? 'done' : 'in_progress';
    section.classList.toggle('done', done);
    section.querySelectorAll('input').forEach(function (input) {
      input.readOnly = done;
    });
    section.querySelectorAll(
      'button.add-field, button.add-row, button.delete-row, button.rotate, button.finish-sheet, ' +
      'button.panel-add, button.panel-undo'
    ).forEach(function (button) { button.disabled = done; });
    const finish = section.querySelector('button.finish-sheet');
    if (finish) finish.hidden = done;
    const fix = section.querySelector('button.fix-sheet');
    if (fix) fix.hidden = !done;
    const status = section.querySelector('.sheet-status');
    if (status) status.textContent = done ? 'лист завершён' : 'в работе';
  }

  function finishSheet(section) {
    section.dataset.doneAt = new Date().toISOString();
    applyStatus(section, true);
    saveLocal();
    downloadDone(section);
    notify('Лист завершён. Файл ' + DONE_PREFIX + section.dataset.photo +
      '.json скачан. Положите его в tests\\corpus_local\\vision-reference-done\\ '
      + 'и запустите tools\\vision_reference_apply.py.', 'ok');
  }

  function fixSheet(section) {
    applyStatus(section, false);
    section.dataset.doneAt = '';
    saveLocal();
    notify('Лист снова в работе. Старый файл завершённого листа замените после нового завершения.',
      'warn');
  }

  function saveSheet(section) {
    const saved = saveLocal();
    downloadProgress();
    notify(saved
      ? 'Лист сохранён в браузере; файл прогресса скачан. Его можно загрузить кнопкой «Загрузить прогресс».'
      : 'Файл прогресса скачан; браузер сохранить не смог. Держите файл на диске.',
      saved ? 'ok' : 'warn');
  }

  function clearSection(section) {
    section.querySelectorAll('tbody tr').forEach(function (row) { row.remove(); });
    section.dataset.orientation = '0';
    section.dataset.doneAt = '';
    section._draft = Object.assign({}, DEFAULT_RECT);
    section.querySelector('.panel-field').value = '';
    section.querySelector('.panel-value').value = '';
    section.querySelector('.panel-note').value = '';
    applyStatus(section, false);
    const label = section.querySelector('.orientation-label');
    if (label) label.textContent = 'Поворот: 0°';
    applyView(section);
    updatePanel(section);
  }

  function applySheetState(section, state) {
    const rows = Array.isArray(state.rows) ? state.rows : [];
    const first = rows[0] || {};
    const orientation = Number(state.orientation != null ? state.orientation
      : (first.orientation || 0));
    section.querySelectorAll('tbody tr').forEach(function (row) { row.remove(); });
    section.dataset.orientation = String(orientation);
    section.dataset.doneAt = state.doneAt || first.date || '';
    section._draft = state.draft ? Object.assign({}, state.draft)
      : Object.assign({}, DEFAULT_RECT);
    const panel = state.panel || {};
    section.querySelector('.panel-field').value = panel.field != null ? String(panel.field) : '';
    section.querySelector('.panel-value').value = panel.value != null ? String(panel.value) : '';
    section.querySelector('.panel-note').value = panel.note != null ? String(panel.note) : '';
    rows.forEach(function (rowState) {
      const row = makeRow(section, rowState);
      section.querySelector('tbody').appendChild(row);
    });
    applyStatus(section, state.status === 'done' ||
      rows.some(function (row) { return row.status === 'done'; }));
    const label = section.querySelector('.orientation-label');
    if (label) label.textContent = 'Поворот: ' + orientation + '°';
    applyView(section);
    updatePanel(section);
  }

  function restoreFromData(data, clearAll) {
    let count = 0;
    if (data && data.sheets && typeof data.sheets === 'object') {
      if (clearAll) {
        document.querySelectorAll('section.photo-card').forEach(clearSection);
      }
      document.querySelectorAll('section.photo-card').forEach(function (section) {
        const state = data.sheets[section.dataset.photo];
        if (state) {
          applySheetState(section, state);
          count += 1;
        }
      });
      return count;
    }
    if (Array.isArray(data)) {
      const groups = {};
      data.forEach(function (row) {
        if (!row || !row.photo) return;
        (groups[row.photo] = groups[row.photo] || []).push(row);
      });
      Object.keys(groups).forEach(function (photo) {
        const section = Array.from(document.querySelectorAll('section.photo-card'))
          .find(function (item) { return item.dataset.photo === photo; });
        if (!section) return;
        const rows = groups[photo];
        const first = rows[0] || {};
        applySheetState(section, {
          orientation: first.orientation || 0,
          draft: DEFAULT_RECT,
          status: rows.some(function (row) { return row.status === 'done'; })
            ? 'done' : 'in_progress',
          doneAt: first.date || '',
          rows: rows
        });
        count += 1;
      });
      return count;
    }
    if (data && Array.isArray(data.rows) && data.photo) {
      const section = Array.from(document.querySelectorAll('section.photo-card'))
        .find(function (item) { return item.dataset.photo === data.photo; });
      if (section) {
        applySheetState(section, data);
        count += 1;
      }
    }
    return count;
  }

  function loadProgressFile(file) {
    if (!file) return;
    const reader = new FileReader();
    reader.onload = function () {
      try {
        const data = JSON.parse(reader.result);
        const count = restoreFromData(data, !!(data && data.sheets));
        if (!count) {
          notify('В файле не найдено листов эталона.', 'warn');
          return;
        }
        saveLocal();
        notify('Загружено листов: ' + count + '. Файл прогресса прочитан.', 'ok');
      } catch (error) {
        notify('Файл прогресса не прочитан: это не JSON формы эталона.', 'warn');
      }
    };
    reader.readAsText(file, 'utf-8');
  }

  function autoRestore() {
    let raw = null;
    try { raw = localStorage.getItem(STORAGE_KEY); } catch (error) { return false; }
    if (!raw) return false;
    try {
      const data = JSON.parse(raw);
      const count = restoreFromData(data, true);
      if (count) {
        dirty = false;
        updateSaveState('Восстановлено из сохранения: ' + (data.savedAt || '—'));
        notify('Найдено сохранение в браузере — разметка восстановлена.', 'ok');
        return true;
      }
    } catch (error) {
      notify('Сохранение в браузере не прочитано. Загрузите файл прогресса.', 'warn');
    }
    return false;
  }

  function viewFor(section) {
    const width = Number(section.dataset.width);
    const height = Number(section.dataset.height);
    const orientation = Number(section.dataset.orientation || 0);
    const swapped = orientation === 90 || orientation === 270;
    return swapped ? {w: height, h: width} : {w: width, h: height};
  }

  function drawPhoto(section) {
    const image = section.querySelector('.photo-source');
    const canvas = section.querySelector('.photo-canvas');
    const view = section._view;
    if (!view || !canvas) return;
    const context = canvas.getContext('2d');
    context.clearRect(0, 0, view.w, view.h);
    if (!image || !image.complete || !image.naturalWidth) return;
    const width = Number(section.dataset.width);
    const height = Number(section.dataset.height);
    const orientation = Number(section.dataset.orientation || 0);
    context.save();
    context.translate(view.w / 2, view.h / 2);
    context.rotate(orientation * Math.PI / 180);
    context.drawImage(image, -width / 2, -height / 2, width, height);
    context.restore();
  }

  function applyView(section) {
    const view = viewFor(section);
    section._view = view;
    const canvas = section.querySelector('.photo-canvas');
    const svg = section.querySelector('.overlay');
    if (canvas) {
      canvas.width = view.w;
      canvas.height = view.h;
    }
    if (svg) svg.setAttribute('viewBox', '0 0 ' + view.w + ' ' + view.h);
    drawPhoto(section);
    renderOverlay(section);
  }

  function handleMarkup(cx, cy, name) {
    return '<g class="handle" data-handle="' + name + '">' +
      '<circle cx="' + cx + '" cy="' + cy + '" r="18" fill="transparent"></circle>' +
      '<circle cx="' + cx + '" cy="' + cy + '" r="' + HANDLE_RADIUS + '" ' +
      'fill="#ffffff" stroke="#1f5f99" stroke-width="3"></circle>' +
      '</g>';
  }

  function renderOverlay(section) {
    const svg = section.querySelector('.overlay');
    const view = section._view;
    if (!svg || !view) return;
    const orientation = Number(section.dataset.orientation || 0);
    const frameLabel = section.querySelector('.panel-frame');
    if (frameLabel) {
      frameLabel.textContent = 'Рамка: ' + formatRect(section._draft || DEFAULT_RECT);
    }

    let markup = '';
    section.querySelectorAll('tbody tr').forEach(function (row, index) {
      if (!row._rect) return;
      const display = toDisplay(row._rect, orientation);
      markup += '<rect class="row-frame" x="' + (display.x * view.w) + '" y="' +
        (display.y * view.h) + '" width="' + (display.w * view.w) + '" height="' +
        (display.h * view.h) + '"><title>Строка ' + (index + 1) + '</title></rect>';
      const label = row.querySelector('.rect-text');
      if (label) label.textContent = formatRect(row._rect);
    });

    const display = toDisplay(section._draft || DEFAULT_RECT, orientation);
    const x = display.x * view.w;
    const y = display.y * view.h;
    const w = display.w * view.w;
    const h = display.h * view.h;
    const centerX = x + w / 2;
    const moveY = y + Math.min(18, Math.max(12, h / 2));
    markup += '<rect class="draft-frame" data-handle="move" x="' + x + '" y="' + y +
      '" width="' + w + '" height="' + h + '"></rect>';
    markup += handleMarkup(x, y, 'nw');
    markup += handleMarkup(x + w, y, 'ne');
    markup += handleMarkup(x, y + h, 'sw');
    markup += handleMarkup(x + w, y + h, 'se');
    markup += '<g class="move-handle" data-handle="move">' +
      '<circle cx="' + centerX + '" cy="' + moveY + '" r="18" fill="transparent"></circle>' +
      '<circle cx="' + centerX + '" cy="' + moveY + '" r="12" fill="#1f5f99"></circle>' +
      '<text x="' + centerX + '" y="' + moveY + '" text-anchor="middle" ' +
      'dominant-baseline="central" fill="#ffffff" font-size="14">✥</text></g>';
    svg.innerHTML = markup;
  }

  function makeRow(section, state) {
    const row = document.createElement('tr');
    row._rect = state && state.rect ? Object.assign({}, state.rect)
      : Object.assign({}, section._draft || DEFAULT_RECT);
    row.dataset.rect = JSON.stringify(row._rect);
    const labels = [['field', 'Поле'], ['value', 'Значение'], ['note', 'Примечание']];
    labels.forEach(function (pair) {
      const cell = document.createElement('td');
      const input = document.createElement('input');
      input.type = 'text';
      input.className = pair[0];
      input.autocomplete = 'off';
      input.spellcheck = false;
      input.placeholder = pair[0] === 'field' ? 'поле' : (pair[0] === 'value' ? 'значение' : '');
      input.setAttribute('aria-label', pair[1] + ', ' + section.dataset.photo);
      input.value = state && state[pair[0]] != null ? String(state[pair[0]]) : '';
      cell.appendChild(input);
      row.appendChild(cell);
    });
    const rectCell = document.createElement('td');
    const rectText = document.createElement('span');
    rectText.className = 'rect-text';
    rectText.textContent = formatRect(row._rect);
    rectCell.appendChild(rectText);
    row.appendChild(rectCell);
    const action = document.createElement('td');
    const remove = document.createElement('button');
    remove.type = 'button';
    remove.className = 'delete-row';
    remove.textContent = 'Удалить';
    remove.title = 'Удалить строку';
    action.appendChild(remove);
    row.appendChild(action);
    return row;
  }

  function addRow(section, focusField) {
    const body = section.querySelector('tbody');
    if (!body) return;
    const row = makeRow(section);
    body.appendChild(row);
    renderOverlay(section);
    updateStatus();
    updatePanel(section);
    scheduleAutosave();
    if (focusField) {
      const input = row.querySelector('.field');
      if (input) input.focus();
    }
  }

  function rows() {
    const out = [];
    document.querySelectorAll('section.photo-card').forEach(function (section) {
      sectionRows(section, false).forEach(function (item) { out.push(item); });
    });
    return out;
  }

  function updateStatus() {
    const node = document.getElementById('status');
    if (node) node.textContent = 'Заполнено строк: ' + rows().length;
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

  function pointerPosition(svg, event) {
    const box = svg.getBoundingClientRect();
    return {
      u: clamp((event.clientX - box.left) / box.width, 0, 1),
      v: clamp((event.clientY - box.top) / box.height, 0, 1)
    };
  }

  function startDrag(svg, section, target, event) {
    const orientation = Number(section.dataset.orientation || 0);
    const initial = toDisplay(section._draft || DEFAULT_RECT, orientation);
    drag = {
      svg: svg, section: section, handle: target.dataset.handle,
      pointerId: event.pointerId, initial: initial,
      orientation: orientation, start: pointerPosition(svg, event)
    };
    svg.setPointerCapture(event.pointerId);
  }

  function moveDrag(event) {
    if (!drag || event.pointerId !== drag.pointerId) return;
    const point = pointerPosition(drag.svg, event);
    const initial = drag.initial;
    let rect = {x: initial.x, y: initial.y, w: initial.w, h: initial.h};
    if (drag.handle === 'move') {
      rect.x = clamp(initial.x + (point.u - drag.start.u), 0, 1 - initial.w);
      rect.y = clamp(initial.y + (point.v - drag.start.v), 0, 1 - initial.h);
    } else {
      const right = initial.x + initial.w;
      const bottom = initial.y + initial.h;
      if (drag.handle.indexOf('w') >= 0) {
        rect.x = clamp(point.u, 0, right - MIN_SIZE);
        rect.w = right - rect.x;
      }
      if (drag.handle.indexOf('e') >= 0) {
        rect.w = clamp(point.u, initial.x + MIN_SIZE, 1) - initial.x;
      }
      if (drag.handle.indexOf('n') >= 0) {
        rect.y = clamp(point.v, 0, bottom - MIN_SIZE);
        rect.h = bottom - rect.y;
      }
      if (drag.handle.indexOf('s') >= 0) {
        rect.h = clamp(point.v, initial.y + MIN_SIZE, 1) - initial.y;
      }
    }
    drag.section._draft = fromDisplay(rect, drag.orientation);
    renderOverlay(drag.section);
    scheduleAutosave();
  }

  function endDrag(event) {
    if (!drag || (event && event.pointerId !== drag.pointerId)) return;
    try { drag.svg.releasePointerCapture(drag.pointerId); } catch (ignore) { /* уже отпущено */ }
    drag = null;
    scheduleAutosave();
  }

  function setupSection(section) {
    section.dataset.status = section.dataset.status || 'in_progress';
    section.dataset.doneAt = section.dataset.doneAt || '';
    section.querySelectorAll('tbody tr').forEach(function (row) {
      if (row.dataset.rect) {
        try { row._rect = JSON.parse(row.dataset.rect); } catch (ignore) { /* старый HTML */ }
      }
      if (!row._rect) row._rect = Object.assign({}, DEFAULT_RECT);
    });
    if (!section._draft) section._draft = Object.assign({}, DEFAULT_RECT);
    const orientation = Number(section.dataset.orientation || 0);
    const label = section.querySelector('.orientation-label');
    if (label) label.textContent = 'Поворот: ' + orientation + '°';
    section._view = viewFor(section);
    const svg = section.querySelector('.overlay');
    if (svg) {
      svg.addEventListener('pointerdown', function (event) {
        if (section.classList.contains('done')) return;
        const target = event.target.closest('[data-handle]');
        if (!target) return;
        event.preventDefault();
        startDrag(svg, section, target, event);
      });
      svg.addEventListener('pointermove', moveDrag);
      svg.addEventListener('pointerup', endDrag);
      svg.addEventListener('pointercancel', endDrag);
    }
    const image = section.querySelector('.photo-source');
    if (image) {
      if (image.complete && image.naturalWidth) {
        applyView(section);
      } else {
        image.addEventListener('load', function () { applyView(section); }, {once: true});
        applyView(section);
      }
    } else {
      applyView(section);
    }
    applyStatus(section, false);
    updatePanel(section);
  }

  document.addEventListener('click', function (event) {
    const rotate = event.target.closest('button.rotate');
    if (rotate) {
      const section = rotate.closest('section.photo-card');
      const direction = Number(rotate.dataset.dir || 1);
      section.dataset.orientation = String(
        ((Number(section.dataset.orientation || 0) + direction * 90) % 360 + 360) % 360);
      const label = section.querySelector('.orientation-label');
      if (label) label.textContent = 'Поворот: ' + section.dataset.orientation + '°';
      applyView(section);
      scheduleAutosave();
      return;
    }
    const saveSheetButton = event.target.closest('button.save-sheet');
    if (saveSheetButton) {
      saveSheet(saveSheetButton.closest('section.photo-card'));
      return;
    }
    const finish = event.target.closest('button.finish-sheet');
    if (finish) {
      finishSheet(finish.closest('section.photo-card'));
      return;
    }
    const fix = event.target.closest('button.fix-sheet');
    if (fix) {
      fixSheet(fix.closest('section.photo-card'));
      return;
    }
    const add = event.target.closest('button.add-field, button.add-row');
    if (add) {
      const section = add.closest('section.photo-card');
      addRow(section, add.classList.contains('add-field'));
      return;
    }
    const panelAddButton = event.target.closest('button.panel-add');
    if (panelAddButton) {
      panelAdd(panelAddButton.closest('section.photo-card'));
      return;
    }
    const panelUndoButton = event.target.closest('button.panel-undo');
    if (panelUndoButton) {
      panelUndo(panelUndoButton.closest('section.photo-card'));
      return;
    }
    const remove = event.target.closest('button.delete-row');
    if (remove) {
      const section = remove.closest('section.photo-card');
      remove.closest('tr').remove();
      renderOverlay(section);
      updateStatus();
      updatePanel(section);
      scheduleAutosave();
    }
  });

  document.addEventListener('input', function () {
    const section = event.target.closest('section.photo-card');
    if (section) updatePanel(section);
    updateStatus();
    scheduleAutosave();
  });

  const saveJson = document.getElementById('save-json');
  if (saveJson) saveJson.addEventListener('click', function () {
    flushAutosave();
    download('vision-reference-filled.json', JSON.stringify(rows(), null, 2) + '\n',
      'application/json;charset=utf-8');
  });

  const saveCsv = document.getElementById('save-csv');
  if (saveCsv) saveCsv.addEventListener('click', function () {
    const lines = ['photo,field,value,note,rect,orientation'];
    rows().forEach(function (item) {
      lines.push([item.photo, item.field, item.value, item.note,
        JSON.stringify(item.rect), item.orientation].map(csvCell).join(','));
    });
    download('vision-reference-filled.csv', '\ufeff' + lines.join('\r\n') + '\r\n',
      'text/csv;charset=utf-8');
  });

  const loadButton = document.getElementById('load-progress-button');
  const loadInput = document.getElementById('load-progress');
  if (loadButton && loadInput) {
    loadButton.addEventListener('click', function () { loadInput.click(); });
    loadInput.addEventListener('change', function () {
      if (loadInput.files && loadInput.files[0]) loadProgressFile(loadInput.files[0]);
      loadInput.value = '';
    });
  }

  window.addEventListener('beforeunload', function (event) {
    flushAutosave();
    if (dirty) {
      event.preventDefault();
      event.returnValue = '';
    }
  });
  window.addEventListener('pagehide', flushAutosave);

  document.querySelectorAll('section.photo-card').forEach(setupSection);
  const restored = autoRestore();
  updateStatus();
  if (!restored) updateSaveState('Автосохранение включено');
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


def rect_to_display(rect, orientation):
    """Исходное фото → экран. orientation — поворот по часовой; rect в долях [0..1]."""
    angle = int(orientation) % 360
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


def rect_from_display(rect, orientation):
    """Экран → исходное фото; обратная к rect_to_display."""
    angle = int(orientation) % 360
    x, y, w, h = (float(rect[key]) for key in ("x", "y", "w", "h"))
    if angle == 90:
        return {"x": 1 - (y + h), "y": x, "w": h, "h": w}
    if angle == 180:
        return {"x": 1 - (x + w), "y": 1 - (y + h), "w": w, "h": h}
    if angle == 270:
        return {"x": y, "y": 1 - (x + w), "w": h, "h": w}
    if angle != 0:
        raise ValueError("orientation должна быть 0, 90, 180 или 270")
    return {"x": x, "y": y, "w": w, "h": h}


def image_payload(path, max_width=MAX_WIDTH):
    """Уменьшенная копия JPEG в base64 и её размеры; без апскейла."""
    with Image.open(path) as source:
        image = ImageOps.exif_transpose(source).convert("RGB")
    image.thumbnail((max_width, max_width * 2), Image.Resampling.LANCZOS)
    buffer = io.BytesIO()
    image.save(buffer, format="JPEG", quality=85, optimize=True)
    encoded = base64.b64encode(buffer.getvalue()).decode("ascii")
    return {"uri": "data:image/jpeg;base64," + encoded,
            "width": image.width, "height": image.height}


def image_data_uri(path, max_width=MAX_WIDTH):
    """Только data URI — совместимость с прежними тестами."""
    return image_payload(path, max_width=max_width)["uri"]


def _rect_attr(rect):
    return html.escape(json.dumps(rect, ensure_ascii=False, separators=(",", ":")), quote=True)


def _rect_text(rect):
    return "x=%.4f; y=%.4f; w=%.4f; h=%.4f" % (
        rect["x"], rect["y"], rect["w"], rect["h"])


def _row_html(photo, index, rect=None):
    rect = rect or DEFAULT_RECT
    labels = (("field", "Поле"), ("value", "Значение"), ("note", "Примечание"))
    cells = []
    for name, label in labels:
        aria = "%s, %s, строка %d" % (label, photo, index)
        cells.append(
            '<td><input class="%s" type="text" autocomplete="off" spellcheck="false" '
            'aria-label="%s" placeholder="%s"></td>' % (
                name, html.escape(aria, quote=True),
                "поле" if name == "field" else ("значение" if name == "value" else "")))
    cells.append('<td><span class="rect-text">%s</span></td>' % html.escape(_rect_text(rect)))
    cells.append('<td><button type="button" class="delete-row" title="Удалить строку">'
                 'Удалить</button></td>')
    return '<tr data-rect="%s">%s</tr>' % (_rect_attr(rect), "".join(cells))


def _section_html(photo, payload, rows_per_photo):
    rows = "".join(_row_html(photo, index)
                   for index in range(1, rows_per_photo + 1))
    return """
<section class="photo-card" id="{photo}" data-photo="{photo}" data-orientation="0"
         data-width="{width}" data-height="{height}">
  <div class="photo-head">
    <h2>{photo}</h2>
    <div class="photo-tools">
      <button type="button" class="rotate" data-dir="1"
              aria-label="Повернуть {photo} на 90 градусов по часовой">↻ 90°</button>
      <button type="button" class="rotate" data-dir="-1"
              aria-label="Повернуть {photo} на 90 градусов против часовой">↺ 90°</button>
      <span class="orientation-label">Поворот: 0°</span>
      <span class="sheet-status">в работе</span>
    </div>
  </div>
  <div class="annot-panel">
    <div class="panel-title"><b>Панель разметки</b>
      <span class="panel-frame">Рамка: —</span></div>
    <div class="panel-row">
      <label>Поле
        <input class="panel-field" type="text" autocomplete="off" spellcheck="false"
               placeholder="поле"></label>
      <label class="panel-value-wrap">Значение
        <input class="panel-value" type="text" autocomplete="off" spellcheck="false"
               placeholder="что видно в рамке"></label>
      <label>Примечание
        <input class="panel-note" type="text" autocomplete="off" spellcheck="false"
               placeholder=""></label>
      <button type="button" class="panel-add"
              title="Добавить строку; Следующая строка — после добавления">+ Добавить строку</button>
      <button type="button" class="panel-undo"
              title="Удалить последнюю строку и вернуть её в панель">Отменить последнюю</button>
    </div>
    <div class="panel-recent" aria-live="polite"></div>
  </div>
  <div class="image-stage">
    <img src="{src}" class="photo-source" alt="" hidden>
    <canvas class="photo-canvas" width="{width}" height="{height}" role="img"
            aria-label="Фото {photo} для ручного эталона"></canvas>
    <svg class="overlay" viewBox="0 0 {width} {height}" preserveAspectRatio="none"
         aria-hidden="true"></svg>
  </div>
  <div class="frame-tools">
    <button type="button" class="add-field">+ поле</button>
    <span class="hint">Рамку тяните за любую точку или за ручку ✥; размер — уголками.
      Синяя рамка — новая строка, оранжевые — уже добавленные. Линии таблицы в рамке
      считаются границами поля.</span>
  </div>
  <div class="table-wrap">
    <table>
      <thead><tr><th>Поле</th><th>Значение</th><th>Примечание</th><th>Рамка</th><th></th></tr></thead>
      <tbody>{rows}</tbody>
    </table>
  </div>
  <div class="photo-actions">
    <button type="button" class="add-row">+ строка</button>
    <button type="button" class="save-sheet">Сохранить</button>
    <button type="button" class="finish-sheet">Лист завершён</button>
    <button type="button" class="fix-sheet" hidden>Исправить</button>
  </div>
  <p class="save-help">Готовый лист: скачанный JSON положите в tests\\corpus_local\\vision-reference-done\\
    и запустите tools\\vision_reference_apply.py. Можно передать файл или папку аргументом.</p>
</section>""".format(
        photo=html.escape(photo, quote=True), src=payload["uri"],
        width=payload["width"], height=payload["height"], rows=rows)


def build(output=TARGET, photos=None, photos_dir=PHOTOS_DIR, numbers=PHOTO_NUMBERS,
          rows_per_photo=INITIAL_ROWS, max_width=MAX_WIDTH):
    """Собрать локальный HTML. photos — список (id, путь) для тестов."""
    entries = list(photos) if photos is not None else photo_files(photos_dir, numbers)
    sections = []
    for photo, path in entries:
        payload = image_payload(path, max_width=max_width)
        sections.append(_section_html(photo, payload, rows_per_photo))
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
    <p><b>Наведите рамку на значение и нажмите «+ поле».</b> В значение пишите то,
       что видно в рамке: число, слово, строку, предложение или несколько ячеек;
       подходит и печатный, и рукописный текст. Одна строка — одно поле.</p>
    <p>Поверните фото кнопкой, чтобы текст читался. Последний поворот сохранится
       как правильная ориентация чтения этого фото (orientation). Рамка движется
       за любую точку или за ручку ✥, размер меняется уголками.</p>
    <p>Если не читается — напишите <b>«не видно»</b>. Если в рамке линии таблицы,
       края рамки и линии считаются границами поля.</p>
    <p class="warn">ПДн не вписывайте: ФИО, адрес, телефон, паспорт, длинный номер.
       Для таких полей напишите «ПДн/номер» без значения.</p>
    <p><b>Сохранение.</b> «Сохранить» на листе запоминает его в браузере и скачивает файл
       прогресса; изменения также автосохраняются. «Загрузить прогресс» вернёт все листы из
       файла; «Лист завершён» скачает готовый JSON для папки
       tests\\corpus_local\\vision-reference-done\\ и запуска tools\\vision_reference_apply.py.</p>
    <p><b>Панель разметки.</b> Введите значение (при желании поле и примечание) и нажмите
       «+ Добавить строку» — строка уйдёт в таблицу, а две последние останутся в панели.
       «Отменить последнюю» удалит последнюю строку и вернёт её в панель.</p>
    <p>Ответы VLM и Tesseract здесь не показываются: эталон независимый.
       Фото встроены в файл, интернет не нужен.</p>
  </div>
  <div class="toolbar">
    <button type="button" id="save-json" class="primary">Сохранить JSON</button>
    <button type="button" id="save-csv">Скачать CSV</button>
    <button type="button" id="load-progress-button">Загрузить прогресс</button>
    <input type="file" id="load-progress" accept=".json,application/json" hidden>
    <span id="status">Заполнено строк: 0</span>
    <span id="save-state" class="save-state">Автосохранение включено</span>
  </div>
  <div id="notice" class="notice" hidden></div>
</header>
<main>{sections}</main>
<footer>Локальный файл. rect — x,y,w,h в долях исходного фото; orientation — 0/90/180/270
  по часовой. Заполненный JSON и CSV в git не коммитить.</footer>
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
    parser.add_argument("--rows", type=int, default=INITIAL_ROWS,
                        help="начальные пустые строки на фото (по умолчанию 0)")
    args = parser.parse_args()
    target = build(output=args.output, photos_dir=args.photos_dir,
                   rows_per_photo=args.rows, max_width=args.max_width)
    print(target)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
