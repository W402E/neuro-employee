# -*- coding: utf-8 -*-
"""Режим «Макет» внутри приложения «Нейро-сотрудник».

Нажали вкладку «Макет» — поверх страницы появляются рамки у всех блоков.
Каждый блок можно тащить мышью за рамку и тянуть за уголок (размер).
Положение пишется в файл макет_страницы.json рядом с приложением.

Никаких новых блоков не добавляется: двигаются те, что уже есть на странице.
"""
from __future__ import annotations

import json
import os

import streamlit as st

BASE = os.path.dirname(os.path.abspath(__file__))
LAYOUT_FILE = os.path.join(BASE, "макет_страницы.json")

HTML = """
<div id="bar">
  <b>Режим макета</b>
  <span id="msg">тащите блоки за рамку, за уголок — размер</span>
  <button id="save" type="button">Сохранить</button>
  <button id="reset" type="button">Вернуть как было</button>
</div>
"""

CSS = """
#bar { position: fixed; left: 12px; bottom: 12px; z-index: 99999; display: flex; gap: 8px;
       align-items: center; background: rgba(20,32,46,.95); color: #fff; padding: 8px 12px;
       border-radius: 10px; font: 14px "Segoe UI", Arial, sans-serif; }
#bar button { padding: 4px 10px; font-size: 14px; cursor: pointer; }
.frame { position: fixed; z-index: 99990; border: 2px dashed #ff9f1c; pointer-events: auto;
         box-sizing: border-box; }
.frame .knob { position: absolute; right: -2px; bottom: -2px; width: 18px; height: 18px;
               background: #ff9f1c; cursor: nwse-resize; }
"""

JS = r"""
export default function (component) {
  const { parentElement, setStateValue } = component
  const msg = () => parentElement.querySelector('#msg')
  const setMsg = (t) => { const m = msg(); if (m) m.textContent = t }

  // уже включено? повторный вызов не должен плодить рамки
  if (window.__maketOn) { setMsg('режим макета уже включён'); return }
  window.__maketOn = true

  const root = document.querySelector('.block-container') || document.querySelector('.stApp') || document.body
  const candidates = Array.from(root.querySelectorAll('[data-testid="stVerticalBlock"] > div'))
  const els = candidates.filter((el) => {
    const r = el.getBoundingClientRect()
    return r.width > 60 && r.height > 24 && r.bottom > 0 && r.top < window.innerHeight
  })

  const frames = []
  const moved = new Map()

  function makeFrame(el, i) {
    const f = document.createElement('div')
    f.className = 'frame'
    const knob = document.createElement('div')
    knob.className = 'knob'
    f.appendChild(knob)
    document.body.appendChild(f)
    frames.push({ el, f, knob })

    let drag = null
    f.addEventListener('mousedown', (e) => {
      if (e.target === knob) {
        drag = { mode: 'resize', sx: e.clientX, sy: e.clientY, w: el.offsetWidth, h: el.offsetHeight }
      } else {
        drag = { mode: 'move', sx: e.clientX, sy: e.clientY,
                 tx: el.__tx || 0, ty: el.__ty || 0 }
      }
      e.preventDefault(); e.stopPropagation()
    })
    window.addEventListener('mousemove', (e) => {
      if (!drag) return
      if (drag.mode === 'move') {
        el.__tx = drag.tx + (e.clientX - drag.sx)
        el.__ty = drag.ty + (e.clientY - drag.sy)
        el.style.transform = 'translate(' + el.__tx + 'px,' + el.__ty + 'px)'
        el.style.position = 'relative'
        el.style.zIndex = '50'
        moved.set(i, { dx: el.__tx, dy: el.__ty })
      } else {
        el.style.width = Math.max(60, drag.w + (e.clientX - drag.sx)) + 'px'
        el.style.height = Math.max(30, drag.h + (e.clientY - drag.sy)) + 'px'
        moved.set(i, { w: el.offsetWidth, h: el.offsetHeight, dx: el.__tx || 0, dy: el.__ty || 0 })
      }
      sync()
    })
    window.addEventListener('mouseup', () => { drag = null })
    return f
  }

  els.forEach((el, i) => makeFrame(el, i))

  function sync() {
    frames.forEach(({ el, f }) => {
      const r = el.getBoundingClientRect()
      f.style.left = r.left + 'px'
      f.style.top = r.top + 'px'
      f.style.width = r.width + 'px'
      f.style.height = r.height + 'px'
    })
  }
  sync()
  window.addEventListener('scroll', sync, true)
  window.addEventListener('resize', sync)

  const save = parentElement.querySelector('#save')
  if (save) save.onclick = () => {
    const out = []
    moved.forEach((v, i) => out.push({ index: i, dx: v.dx || 0, dy: v.dy || 0, w: v.w || 0, h: v.h || 0 }))
    setStateValue('shifts', JSON.stringify(out))
    setMsg('сохранено: ' + out.length + ' блок(ов)')
  }
  const reset = parentElement.querySelector('#reset')
  if (reset) reset.onclick = () => {
    frames.forEach(({ el }) => { el.style.transform = ''; el.style.width = ''; el.style.height = '' })
    moved.clear(); sync(); setMsg('вернули как было')
  }
}
"""

_MAKET = st.components.v2.component("page_maket", html=HTML, css=CSS, js=JS)


def load_shifts() -> list[dict]:
    if not os.path.exists(LAYOUT_FILE):
        return []
    try:
        with open(LAYOUT_FILE, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return []


def save_shifts(shifts: list[dict]) -> None:
    with open(LAYOUT_FILE, "w", encoding="utf-8") as f:
        json.dump(shifts, f, ensure_ascii=False, indent=2)


def layout_editor(editable: bool = True, key: str = "page_maket"):
    """Включить режим макета: рамки и перетаскивание существующих блоков."""
    result = _MAKET(key=key, data={"saved": load_shifts()}, height=0, on_shifts_change=lambda: None)
    raw = getattr(result, "shifts", None)
    if raw:
        try:
            parsed = json.loads(raw)
            if parsed != load_shifts():
                save_shifts(parsed)
        except Exception:
            pass
    return result


# --- серо-металлический фон из мелких неравнобедренных треугольников ---
_FON_SVG = (
    "<svg xmlns='http://www.w3.org/2000/svg' width='36' height='36'>"
    "<defs><linearGradient id='m' x1='0' y1='0' x2='1' y2='1'>"
    "<stop offset='0' stop-color='#a9aeb4'/><stop offset='0.5' stop-color='#8d9399'/>"
    "<stop offset='1' stop-color='#b6bbc1'/></linearGradient></defs>"
    "<rect width='36' height='36' fill='url(#m)'/>"
    "<path d='M0 0 L16 3 L5 19 Z' fill='#6c7278' opacity='0.55'/>"
    "<path d='M16 3 L36 0 L24 14 Z' fill='#c3c8ce' opacity='0.35'/>"
    "<path d='M5 19 L24 14 L18 36 Z' fill='#5f656b' opacity='0.45'/>"
    "<path d='M24 14 L36 0 L36 30 Z' fill='#b0b5bb' opacity='0.4'/>"
    "<path d='M36 30 L18 36 L5 19 Z' fill='#777d83' opacity='0.3'/>"
    "</svg>"
)


def metal_background() -> None:
    css = """
    <style>
    .stApp {
        background-image: url("data:image/svg+xml;utf8,%s");
        background-size: 36px 36px;
        background-repeat: repeat;
    }
    </style>
    """ % _FON_SVG
    st.html(css)
