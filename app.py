# -*- coding: utf-8 -*-
r"""NEURO-EMPLOYEE — фронтенд на Streamlit (English identifiers, 23.11.2026).

Зачем этот файл: куратор вернул этап 4 на доработку с формулировкой «финальная версия проекта —
это полноценный продукт, который предоставляет пользователю возможность его использовать…
В Вашем случае используется только среда Google Colab». Его предложение — Streamlit.

Что делает приложение:
  * «Документ»: загрузить PDF/фото → прочитать (Тесект или текстовый слой) → определить вид
    документа → вытащить поля правилами → показать карточку «куда идёт в учёте» → рамки
    значимости (ПДн, секрет, оплата, API-ключ, идентиф.) → QR и штрих-коды → сверка кодов
    по классификаторам → оригинал рядом с полями.
  * «Вопрос по законам»: карточки законов (первый лист с грифом) → полный просмотр всех листов,
    затем ответ по базе знаний со ссылкой на пункт и проверкой кодом.
  * «Сокращения»: библиотека с подсказками, счётчиком и добавлением своих значений.
  * «О приложении»: объём, требования, что установить — числа считаются при запуске.

Запуск локально:  streamlit run app.py
"""
import base64
import importlib
import io
import os
import platform
import sys
import tempfile

import pandas as pd
import streamlit as st

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import blanks              # noqa: E402
import check_base          # noqa: E402
import codes               # noqa: E402
import core                # noqa: E402
import glossary            # noqa: E402
import laws                # noqa: E402
import reader                # noqa: E402
import receipt             # noqa: E402
import receipt_advocate   # noqa: E402
import receipt_compare    # noqa: E402
import receipt_estimate   # noqa: E402
import schema              # noqa: E402
import sitemap             # noqa: E402
import title_page            # noqa: E402
import recognition         # noqa: E402
import document_io         # noqa: E402
import doc_tray            # noqa: E402
import table_grid          # noqa: E402
import settings            # noqa: E402
import logging_utils       # noqa: E402
from services import act_service, docgen, rules_service  # noqa: E402
from services.document_service import (  # noqa: E402
    analyse_text as _analyse_text,
    doc_fields_overlay,
    qr_text,
    trace_rows,
)
from streamlit.components.v1 import declare_component as _declare_component  # noqa: E402

_DOC_STRIP = _declare_component(
    "doc_strip",
    path=os.path.join(os.path.dirname(os.path.abspath(__file__)), "components", "doc_strip"),
)

st.set_page_config(page_title="Нейросотрудникѣ", page_icon="🏢", layout="wide")

DEMO_DOCUMENT = """АКТ № 47-ВК
проверки состояния и функционирования вентиляционных каналов

Объект: многоквартирный дом № 12 по ул. Ленина
Дата составления: 20.03.2026
Основание (договор): договор № 9 от 11.01.2026
Заказчик: ООО «Управляющая компания Сервис-Пример»
Исполнитель: ИП Пилюгин А. В., телефон 8 487 231-30-10
Прибор: анемометр, заводской номер 1234, поверка до 14.02.2027
Проверено каналов: 18
Результат: тяга обеспечена во всех 18 каналах
Выявленные дефекты: не выявлены
Срок следующей проверки: август—сентябрь 2026
Подпись исполнителя: имеется
"""

BUILD = "30.11.2026, сборка 4 · схема сайта блоками"

QUESTION_EXAMPLES = (
    "Как часто проверяют дымовые и вентиляционные каналы в многоквартирном доме?",
    "Кто обеспечивает надлежащее содержание дымовых и вентиляционных каналов?",
    "Что указывают в акте обследования дымовых и вентиляционных каналов?",
    "Какие осмотры общего имущества бывают и когда проводятся текущие?",
    "Какая минимальная температура воздуха должна быть в квартире?",
)


# --------------------------------------------------------------------------------- утилиты экрана
def engine_available():
    """Есть ли локальный движок Ollama (на облаке его нет — это нормально).

    Проверка одна на весь проект — в core.engine_live; здесь только имя для экрана.
    """
    return core.engine_live()


@st.cache_data(show_spinner=False, max_entries=8)
def analyse_text(pages, name):
    """Кэш разбора; логика — в services.document_service."""
    return _analyse_text(pages, name)

def document_image(path, scale=1.0, shift_x=0.5, shift_y=0.5):
    """Картинка документа для показа.

    scale  — приближение: 1 = весь sheet; 8 = узкая полоса, но в полном разрешении;
    shift_x, shift_y — положение лупы (0…1) по ширине и высоте.

    Для PDF область рендерится заново с большим увеличением — поэтому буквы остаются
    резкими, а не растянутыми. Для фото берётся исходный файл без уменьшения.
    """
    try:
        import cv2
        import numpy as np
        import pymupdf

        share = 1.0 / max(scale, 1.0)                 # какую часть sheetа показываем
        left_edge = min(max(shift_x - share / 2, 0.0), 1.0 - share)
        top_edge = min(max(shift_y - share / 2, 0.0), 1.0 - share)

        if str(path).lower().endswith(".pdf"):
            document = pymupdf.open(path)
            try:
                pdf_page = document[0]
                page_rect = pdf_page.rect
                clip_rect = pymupdf.Rect(
                    page_rect.x0 + page_rect.width * left_edge,
                    page_rect.y0 + page_rect.height * top_edge,
                    page_rect.x0 + page_rect.width * (left_edge + share),
                    page_rect.y0 + page_rect.height * (top_edge + share))
                # увеличение подбираем так, чтобы картинка была около 1600 точек
                target_points = 1600.0
                zoom_factor = target_points / max(1.0, max(clip_rect.width, clip_rect.height))
                zoom_factor = min(max(zoom_factor, 2.0), 12.0)
                blob = pdf_page.get_pixmap(matrix=pymupdf.Matrix(zoom_factor, zoom_factor),
                                           clip=clip_rect).tobytes("png")
            finally:
                document.close()
        else:
            with open(path, "rb") as source_stream:
                blob = source_stream.read()

        picture = cv2.imdecode(np.frombuffer(blob, dtype=np.uint8), cv2.IMREAD_COLOR)
        if picture is None:
            return None

        if not str(path).lower().endswith(".pdf"):
            # фото: вырезаем область из оригинала, без растяжения
            height_px, width_px = picture.shape[:2]
            x0 = int(width_px * left_edge)
            y0 = int(height_px * top_edge)
            x1 = int(width_px * (left_edge + share))
            y1 = int(height_px * (top_edge + share))
            picture = picture[y0:y1, x0:x1]
            longest_side = max(picture.shape[:2])
            if longest_side > 1800:
                ratio = 1800 / longest_side
                picture = cv2.resize(picture, (int(picture.shape[1] * ratio),
                                                 int(picture.shape[0] * ratio)))

        try:                                  # определение rotate90а не должно гасить показ
            angle = recognition.orientation_angle_image(blob)
            if angle in (90, 180, 270):
                rotation_by_angle = {90: cv2.ROTATE_90_CLOCKWISE, 180: cv2.ROTATE_180,
                            270: cv2.ROTATE_90_COUNTERCLOCKWISE}
                picture = cv2.rotate(picture, rotation_by_angle[angle])
        except Exception:                     # noqa: BLE001
            pass
        return cv2.cvtColor(picture, cv2.COLOR_BGR2RGB)
    except Exception:      # noqa: BLE001
        return None



def _viewer_page(image_src):
    """Собрать страницу просмотра с инструментами (картинка уже внутри, как data URL).

    Поворот не ломает вёрстку: картинка живёт в «сцене», размеры которой подгоняются
    под повёрнутый лист, так что лист всегда остаётся в пределах окна и его можно
    вернуть кнопкой «сброс» или следующим поворотом.
    """
    return """<!DOCTYPE html><html lang="ru"><head><meta charset="utf-8">
<title>Оригинал документа — просмотр</title>
<style>
 body { margin:0; font-family:"Segoe UI", Arial, sans-serif; background:#20242a; color:#fff; }
 .tools { position:sticky; top:0; display:flex; gap:8px; align-items:center; flex-wrap:wrap;
          padding:8px 10px; background:#1f242b; border-bottom:1px solid #3a4048; z-index:5; }
 .tools button { padding:7px 14px; border:1px solid #6b7a8c; background:#3b4552; color:#fff;
                 border-radius:6px; cursor:pointer; font-size:14px; font-weight:600; }
 .tools button:hover { background:#48545f; }
 .tools input[type=range] { width:170px; }
 .tools .info { font-size:14px; color:#fff; margin-left:auto; font-weight:600; }
 .holder { padding:12px; display:flex; justify-content:center; align-items:flex-start;
           overflow:auto; box-sizing:border-box; }
 .stage { position:relative; flex:0 0 auto; }
 img.doc { position:absolute; left:50%; top:50%; display:block; background:#fff;
           transform-origin:center center; }
</style></head><body>
<div class="tools">
  <button onclick="zoomStep(-1)">−</button>
  <button onclick="zoomStep(1)">+</button>
  <input type="range" id="zoom" min="1" max="10" step="0.5" value="1" oninput="setZoom(this.value)">
  <button onclick="invert()">инверсия</button>
  <button onclick="turn()">поворот 90°</button>
  <button onclick="resetAll()">сброс</button>
  <button onclick="fullScreen()">во весь экран</button>
  <button onclick="save()">скачать</button>
  <span class="info" id="info">увеличение 1×</span>
</div>
<div class="holder" id="holder">
  <div class="stage" id="stage">
    <img class="doc" id="doc" src="__SRC__" alt="оригинал документа">
  </div>
</div>
<script>
let zoomLevel = 1, angle = 0, inverted = false;
const doc = document.getElementById('doc');
const info = document.getElementById('info');
const stage = document.getElementById('stage');
const holder = document.getElementById('holder');
function fitScale() {
  const w = doc.naturalWidth || 1, h = doc.naturalHeight || 1;
  const rotated = (angle % 180) !== 0;
  const baseWidth = rotated ? h : w;
  const avail = Math.max(200, window.innerWidth - 30);
  return Math.min(1, avail / baseWidth);
}
function update() {
  const w = doc.naturalWidth || 1, h = doc.naturalHeight || 1;
  const rotated = (angle % 180) !== 0;
  const baseWidth = rotated ? h : w, baseHeight = rotated ? w : h;
  const scale = zoomLevel * fitScale();
  stage.style.width = Math.round(baseWidth * scale) + 'px';
  stage.style.height = Math.round(baseHeight * scale) + 'px';
  doc.style.transform = 'translate(-50%, -50%) rotate(' + angle + 'deg) scale(' + scale + ')';
  doc.style.filter = inverted ? 'invert(1)' : 'none';
  info.textContent = 'увеличение ' + zoomLevel + '×'
    + (angle ? ' · поворот ' + angle + '°' : '')
    + (inverted ? ' · инверсия' : '');
}
function zoomStep(step) {
  zoomLevel = Math.min(10, Math.max(1, zoomLevel + step));
  document.getElementById('zoom').value = zoomLevel;
  update();
}
function setZoom(value) { zoomLevel = parseFloat(value); update(); }
function invert() { inverted = !inverted; update(); }
function turn() { angle = (angle + 90) % 360; update(); }
function resetAll() { zoomLevel = 1; angle = 0; inverted = false;
                      document.getElementById('zoom').value = 1; update(); }
function fullScreen() {
  if (document.fullscreenElement) { document.exitFullscreen(); }
  else { holder.requestFullscreen().catch(function () {}); }
}
function save() {
  const link = document.createElement('a');
  link.href = doc.src;
  link.download = 'документ.png';
  link.click();
}
document.addEventListener('wheel', function (event) {
  if (!event.ctrlKey) { return; }
  event.preventDefault();
  zoomStep(event.deltaY < 0 ? 0.5 : -0.5);
}, {passive: false});
window.addEventListener('resize', update);
if (doc.complete) { update(); } else { doc.addEventListener('load', update); }
</script></body></html>""".replace("__SRC__", image_src)


def loupe_viewer(image, height=760):
    """Документ и две кнопки: «Лупа» (колесо меняет кратность) и «Открыть в новой вкладке»."""
    try:
        import base64                       # noqa: PLC0415
        import io                           # noqa: PLC0415
        import numpy as np                  # noqa: PLC0415
        from PIL import Image               # noqa: PLC0415

        picture = np.asarray(image)
        if picture.ndim != 3 or picture.shape[2] < 3:
            raise ValueError("картинка не в цвете RGB")
        sheet_image = Image.fromarray(picture[:, :, :3].astype("uint8"))
        # Большие фото подрезаем до 3000 точек: страница целиком едет в браузер
        # одной строкой, а на экране всё равно больше не покажется.
        if max(sheet_image.size) > 3000:
            share = 3000.0 / max(sheet_image.size)
            sheet_image = sheet_image.resize((max(1, int(sheet_image.width * share)), max(1, int(sheet_image.height * share))),
                               Image.LANCZOS)
        png_buffer = io.BytesIO()
        sheet_image.save(png_buffer, format="PNG")
        image_b64 = base64.b64encode(png_buffer.getvalue()).decode("ascii")
        page_b64 = base64.b64encode(
            _viewer_page("data:image/png;base64," + image_b64).encode("utf-8")).decode("ascii")
    except Exception as problem:      # noqa: BLE001
        st.info("Лупа не собралась: %s. Смотрите просмотр выше." % type(problem).__name__)
        return

    markup = """
<!DOCTYPE html><html lang="ru"><head><meta charset="utf-8">
<style>
  * { box-sizing: border-box; }
  html, body { height:100%; }
  body { margin:0; font-family:"Segoe UI", Arial, sans-serif; color:#15233a;
         background:#f7f9fc; }
  .bar { display:flex; gap:6px; align-items:center; padding:6px 8px; background:#eef4fa;
         border:1px solid #d3dfec; border-radius:8px 8px 0 0; flex-wrap:wrap; }
  .bar button { padding:7px 14px; border:1px solid #8fa3ba; background:#fff; border-radius:6px;
                cursor:pointer; font-size:14px; font-weight:600; }
  .bar button.on { background:#1f5f9e; color:#fff; border-color:#1f5f9e; }
  .bar button.main { background:#1f5f9e; color:#fff; border-color:#1f5f9e; }
  .status { font-size:13px; color:#41536a; margin-left:auto; }
  .view { position:relative; height:calc(100% - 48px); overflow:auto; background:#fff;
          border:1px solid #d3dfec; border-top:0; border-radius:0 0 8px 8px; }
  img.sheet { display:block; width:100%; }
  .loupe { position:absolute; width:190px; height:190px; border-radius:50%;
           border:3px solid #1f5f9e; box-shadow:0 6px 16px rgba(20,40,80,.35);
           background-repeat:no-repeat; background-color:#fff; pointer-events:none;
           display:none; z-index:20; }
  .hint { font-size:12px; color:#5a6b80; padding:4px 8px; }
</style></head><body>
<div style="height:100%">
  <div class="bar">
    <button id="loupeBtn" onclick="toggleLoupe()">Лупа</button>
    <button class="main" onclick="openInNewTab()">Открыть в новой вкладке</button>
    <span class="status" id="status">обычный вид</span>
  </div>
  <div class="view" id="viewArea">
    <img class="sheet" id="sheet" src="data:image/png;base64,__IMAGE__" alt="оригинал документа">
    <div class="loupe" id="loupe"></div>
  </div>
  <div class="hint" id="hint">Документ занимает всю область. «Лупа» включает кружок: ведите курсор
    по листу, колесо мыши меняет кратность 2…10×, повторное нажатие выключает.
    «Открыть в новой вкладке» — отдельная страница браузера со всеми инструментами
    (если браузер не пускает новую вкладку, та же страница покажется здесь).</div>
</div>
<script>
const PAGE_B64 = "__PAGE__";
let loupeZoom = 3, loupeOn = false;
const sheet = document.getElementById('sheet');
const loupe = document.getElementById('loupe');
const viewArea = document.getElementById('viewArea');
const statusText = document.getElementById('status');
const loupeBtn = document.getElementById('loupeBtn');

function refreshView() {
  loupeBtn.classList.toggle('on', loupeOn);
  if (!loupeOn) { loupe.style.display = 'none'; }
  statusText.textContent = loupeOn ? ('лупа ' + loupeZoom + '× · колесо меняет кратность')
                                   : 'обычный вид · нажмите «Лупа»';
}
function toggleLoupe() { loupeOn = !loupeOn; refreshView(); }

viewArea.addEventListener('mousemove', (event) => {
  if (!loupeOn) { return; }
  const box = sheet.getBoundingClientRect();
  if (box.width < 10 || box.height < 10) { return; }
  const x = event.clientX - box.left;
  const y = event.clientY - box.top;
  if (x < 0 || y < 0 || x > box.width || y > box.height) { loupe.style.display = 'none'; return; }
  const size = 190;
  const frameBox = viewArea.getBoundingClientRect();   // где на экране сама область листа
  const pointX = box.left - frameBox.left + viewArea.scrollLeft + x;
  const pointY = box.top - frameBox.top + viewArea.scrollTop + y;
  loupe.style.backgroundImage = 'url("' + sheet.src + '")';
  loupe.style.backgroundSize = (box.width * loupeZoom) + 'px ' + (box.height * loupeZoom) + 'px';
  loupe.style.left = (pointX - size / 2) + 'px';
  loupe.style.top = (pointY - size / 2) + 'px';
  loupe.style.backgroundPosition = (-(x * loupeZoom - size / 2)) + 'px ' +
                                   (-(y * loupeZoom - size / 2)) + 'px';
  loupe.style.display = 'block';
});
viewArea.addEventListener('mouseleave', () => { loupe.style.display = 'none'; });
viewArea.addEventListener('wheel', (event) => {
  if (!loupeOn) { return; }
  event.preventDefault();
  loupeZoom = Math.min(10, Math.max(2, loupeZoom + (event.deltaY < 0 ? 0.5 : -0.5)));
  statusText.textContent = 'лупа ' + loupeZoom + '× · колесо меняет кратность';
}, {passive: false});

function openInNewTab() {
  const pageHtml = decodeURIComponent(escape(atob(PAGE_B64)));
  try {
    // Надёжный путь: ссылка на blob-страницу открывается в новой вкладке.
    const blob = new Blob([pageHtml], {type: 'text/html;charset=utf-8'});
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.target = '_blank';
    link.rel = 'noopener';
    document.body.appendChild(link);
    link.click();
    link.remove();
    setTimeout(function () { URL.revokeObjectURL(url); }, 60000);
    statusText.textContent = 'страница открыта в новой вкладке';
    return;
  } catch (error) { /* запасной путь ниже */ }
  let viewer = null;
  try { viewer = window.open('', '_blank'); } catch (error) { viewer = null; }
  if (viewer && viewer.document) {
    viewer.document.open();
    viewer.document.write(pageHtml);
    viewer.document.close();
    statusText.textContent = 'страница открыта в новой вкладке';
    return;
  }
  // Браузер не дал новую вкладку — показываем ту же страницу здесь же.
  document.open();
  document.write(pageHtml);
  document.close();
}
refreshView();
</script></body></html>
"""
    markup = markup.replace("__IMAGE__", image_b64).replace("__PAGE__", page_b64)
    if hasattr(st, "iframe"):
        st.iframe(markup, height=height)
    else:
        import streamlit.components.v1 as components   # noqa: PLC0415
        components.html(markup, height=height, scrolling=False)




# --------------------------------------------------------------------------------- вкладки
def _thumb_png(image):
    """Маленькое превью документа (PNG-байты) для чипа у загрузчика."""
    if image is None:
        return None
    try:
        import numpy as np
        from PIL import Image
        pil = Image.fromarray(np.asarray(image)[:, :, :3].astype("uint8"))
        pil.thumbnail((140, 110))
        buffer = io.BytesIO()
        pil.save(buffer, format="PNG")
        return buffer.getvalue()
    except Exception:      # noqa: BLE001
        return None


def _doc_kind(name):
    """Короткий тип для значка чипа: PDF, JPG, PNG…"""
    ext = (name.rsplit(".", 1)[1] if "." in name else "").lower()
    return {"jpg": "jpg", "jpeg": "jpg", "png": "png", "tif": "tif",
            "tiff": "tif", "webp": "webp", "pdf": "pdf"}.get(ext, "файл")


class _UploadedBytes:
    """Объект для document_io.read_document: имя и байты файла из браузера."""

    def __init__(self, name, data):
        self.name = name
        self._data = data

    def getvalue(self):
        return self._data


def _doc_strip_component(docs, active_id):
    """Строка загрузки: кнопка «Загрузить», подсказка, чипы файлов и «+»."""
    payload = [
        {"id": doc["id"], "name": doc["name"], "kind": _doc_kind(doc["name"]),
         "client": doc.get("client", "")}
        for doc in docs
        if doc.get("status") == doc_tray.ACTIVE
    ]
    return _DOC_STRIP(docs=payload, active=active_id or "",
                      max_mb=settings.max_upload_mb(), key="doc_strip")


def _doc_strip_event(event, docs):
    """Применить событие строки загрузки. True — если состояние изменилось."""
    action = event.get("action")
    if action == "select":
        doc = doc_tray.find(docs, event.get("id", ""))
        if doc is not None and doc.get("status") == doc_tray.ACTIVE:
            st.session_state["doc_active"] = doc["id"]
            return True
        return False
    if action == "delete":
        new_active = doc_tray.delete(docs, event.get("id", ""),
                                     st.session_state.get("doc_active"))
        if new_active:
            st.session_state["doc_active"] = new_active
        else:
            st.session_state.pop("doc_active", None)
        return True
    if action == "files":
        changed = False
        for item in event.get("files") or []:
            try:
                raw = base64.b64decode(item.get("data", ""))
            except Exception:      # noqa: BLE001 — битые данные файла
                continue
            uploaded = _UploadedBytes(item.get("name", "файл"), raw)
            try:
                pages_i, name_i, needs_ocr_i, path_i = document_io.read_document(uploaded)
            except document_io.DocumentError as problem:
                st.error(problem.user_text())
                continue
            image_i = document_image(path_i) if path_i else None
            text_i = "".join(page.get("text", "") for page in pages_i)
            fp_i = doc_tray.fingerprint(name_i, text_i)
            if doc_tray.find_fp(docs, fp_i) is not None:
                if path_i:
                    document_io.drop_temp(path_i)
                continue
            if not any(page["text"].strip() for page in pages_i):
                st.error(
                    "**Текст не прочитан.** Причин две: в файле нет текстового слоя (это скан "
                    "или фото) и на этом сервере нет программы распознавания.\n\n"
                    "Что делать: 1) загрузите PDF с текстом; 2) вставьте текст вручную; "
                    "3) запустите приложение на своём компьютере — там фото читается."
                )
                if path_i:
                    document_io.drop_temp(path_i)
                continue
            with st.spinner("Разбираю документ…"):
                result_i = _build_result(pages_i, name_i, path_i)
            doc_i, _added = doc_tray.add(docs, name_i, result_i["text"], "файл", result_i,
                                         image=image_i, needs_ocr=needs_ocr_i)
            doc_i["client"] = item.get("client", "")
            st.session_state["doc_active"] = doc_i["id"]
            changed = True
        return changed
    return False


def _build_result(pages, name, path):
    """Разбор документа: текст → поля → коды → QR → таблица. Временный файл удаляется."""
    result = analyse_text(pages, name)
    if path:
        found = codes.find_codes(path)
        result["qr_text"] = qr_text(found)
        extra = codes.parse_codes(found)
        if extra:
            result["fields"] = core.mark_values(result["fields"] + extra)
            result["codes"] = found
            result["card"] = core.document_card(result["type"], result["fields"], found)
        if not name.lower().endswith(".pdf"):
            try:
                result["table"] = table_grid.find_table(path)
            except Exception:      # noqa: BLE001 — сетка не нашлась: это не ошибка экрана
                result["table"] = None
        document_io.drop_temp(path)
    result["fields"] = doc_fields_overlay(result["fields"], result["text"],
                                          result.get("qr_text", ""), result["type"])
    result["card"] = core.document_card(result["type"], result["fields"],
                                        result.get("codes") or [])
    return result


def tab_document():
    st.subheader("Документ")

    ocr_ready = recognition.has_tesseract()
    if not ocr_ready:
        st.info(
            "**Фото на этом сервере не читается — так и задумано.** Здесь нет программы "
            "распознавания (Тесеракт): в облаке её не установить. Три рабочих пути:\n\n"
            "1. **Загрузите PDF с текстом** (не скан) — читается сразу.\n"
            "2. **Вставьте текст вручную** — переключатель «Откуда берём документ» → «Вставить "
            "текст»: тогда работают поля, смысловая карточка, значимость и черновик акта.\n"
            "3. **Запустить на своём компьютере** — там работает полное чтение фото "
            "(`streamlit run app.py`)."
        )

    docs = st.session_state.setdefault("doc_tray", [])
    source = st.radio("Откуда берём документ",
                      options=["Файл", "Вставить текст", "Показать пример"],
                      index=2 if os.environ.get("NEURO_DEMO") == "1" else 0,
                      horizontal=True, key="doc_source")

    seq = int(st.session_state.get("doc_upload_seq", 0))
    incoming = None     # (pages, name, needs_ocr, path, image, подпись источника)

    if source == "Файл":
        strip_event = _doc_strip_component(docs, st.session_state.get("doc_active"))
        if isinstance(strip_event, dict):
            strip_seq = strip_event.get("seq")
            if strip_seq is not None and strip_seq != st.session_state.get("doc_strip_seq"):
                st.session_state["doc_strip_seq"] = strip_seq
                if _doc_strip_event(strip_event, docs):
                    st.rerun()
    elif source == "Вставить текст":
        pasted = st.text_area("Текст документа", height=220,
                              placeholder="Вставьте сюда текст заявления, акта или чека",
                              key="doc_paste_%d" % seq)
        if not pasted.strip():
            st.caption("Пока пусто. Вставьте текст — и приложение разберёт его так же, как файл.")
        else:
            incoming = ([{"page": 1, "text": pasted}], "текст, вставленный вручную",
                        False, None, None, "текст")
    else:
        if os.environ.get("NEURO_DEMO") == "1":
            demo_files = {
                "Квитанция с текстом": "pdf_text/pdf_text_01.pdf",
                "Квитанция с QR": "qr/qr_01.pdf",
                "Квитанция с ошибкой ИНН": "pdf_text/pdf_text_04.pdf",
            }
            demo_choice = st.selectbox("Демо-документ", list(demo_files), key="doc_demo_choice")
            demo_path = os.path.join(app_root(), "tests", "corpus", demo_files[demo_choice])
            if not os.path.exists(demo_path):
                st.error("Демо-документ не найден: " + demo_path)
                return
            with open(demo_path, "rb") as handle:
                demo_upload = io.BytesIO(handle.read())
            demo_upload.name = os.path.basename(demo_path)
            with st.spinner("Читаю демо-документ…"):
                try:
                    pages, name, needs_ocr, path = document_io.read_document(demo_upload)
                except document_io.DocumentError as problem:
                    st.error(problem.user_text())
                    return
            image = document_image(path) if path else None
            incoming = (pages, name, needs_ocr, path, image, "пример")
        else:
            st.caption("Это встроенный пример акта проверки вентиляционных каналов — чтобы увидеть, "
                       "как работает разбор, без подготовки файла.")
            incoming = ([{"page": 1, "text": DEMO_DOCUMENT}],
                        "пример: акт проверки вентканалов", False, None, None, "пример")

    if incoming is not None:
        pages_i, name_i, needs_ocr_i, path_i, image_i, source_i = incoming
        text_i = "".join(page.get("text", "") for page in pages_i)
        fp_i = doc_tray.fingerprint(name_i, text_i)
        existing = doc_tray.find_fp(docs, fp_i)
        if existing is not None:
            if path_i:
                document_io.drop_temp(path_i)
            # Документ уже в списке — активный не переключаем (иначе выбор
            # другого документа сбрасывался бы на каждом перезапуске).
        elif not any(page["text"].strip() for page in pages_i):
            st.error(
                "**Текст не прочитан.** Причин две: в файле нет текстового слоя (это скан или фото) "
                "и на этом сервере нет программы распознавания.\n\n"
                "Что делать: 1) загрузите PDF с текстом; 2) вставьте текст вручную; "
                "3) запустите приложение на своём компьютере — там фото читается."
            )
            if image_i is None and path_i:
                image_i = document_image(path_i)
            if image_i is not None:
                st.image(image_i, caption="Загруженный снимок: сверьте глазами", width="stretch")
            if path_i:
                document_io.drop_temp(path_i)
            return
        else:
            with st.spinner("Разбираю документ…"):
                result_i = _build_result(pages_i, name_i, path_i)
            doc_i, _added = doc_tray.add(docs, name_i, result_i["text"], source_i, result_i,
                                         image=image_i, needs_ocr=needs_ocr_i)
            doc_i["thumb"] = _thumb_png(image_i)
            st.session_state["doc_active"] = doc_i["id"]
            st.rerun()

    active = doc_tray.active_doc(docs, st.session_state.get("doc_active"))
    if active is None:
        return
    st.session_state["doc_active"] = active["id"]
    result = active["result"]
    image = active.get("image")
    name = active["name"]
    if active.get("needs_ocr"):
        st.warning("В файле нет текстового слоя — читал распознаванием, качество зависит "
                   "от снимка.")
        # Совет по съёмке — только когда распознано мало: иначе он мешает.
        advice = glossary.shooting_advice(
            len(result["text"]),
            sum(1 for symbol in result["text"] if symbol.isdigit()),
            result["type"] or "", is_photo=True)
        if advice:
            st.caption(advice)
    st.session_state["last_document"] = {
        "name": name,
        "type": result["type"],
        "fields": result["fields"],
    }

    st.caption("**Черновик. Требует проверки сотрудником.**")
    if st.button("Собрать документ из этого разбора", key="to_docgen"):
        go_to_page("claim")
    left, right = st.columns((3, 2))
    fields = result["fields"]
    card = result["card"]

    with left:
        st.markdown("### Смысл документа")
        st.markdown("**Вид документа:** %s" % result["type"])
        st.markdown("**Куда идёт в учёте:** %s — %s" % (card["destination"], card["action"]))
        st.markdown("**Обязательно должно быть:** %s" % card["required"])
        if card["missing"]:
            st.error("Не хватает: %s" % ", ".join(card["missing"]))
        elif card["required"] != "—":
            st.success("Всё обязательное на месте")
        if result["blank"]["empty"]:
            st.error("Похоже на **пустой бланк**: метки viewAreaй есть (%s), а значений нет."
                     % ", ".join(result["blank"]["markers"]))

        st.markdown("### Поля документа")
        masks = st.multiselect("Что заменить маской в акте и реестре:",
                               options=list(core.SENSITIVITY.keys()),
                               format_func=lambda key: core.SENSITIVITY[key]["label"],
                               default=["секрет", "ключ"])
        if fields:
            table = []
            for item in fields:
                hidden = item.get("kind") in masks
                table.append({
                    "Поле": ("[" + item.get("label", "") + "] " if item.get("label") else "") + item["field"],
                    "Значение": (core.mask_value(item["value"], item.get("kind"))
                                 if hidden else item["value"]),
                    "Значимость": item.get("label", "—"),
                    "Где": "стр. %s, строка %s" % (item.get("page"), item.get("line")),
                    "Как найдено": item.get("how", ""),
                })
            st.dataframe(table, width="stretch", hide_index=True)
            with st.expander("Трассировка: откуда взято каждое поле"):
                st.dataframe(trace_rows(fields, result.get("checks"), result.get("pages")),
                             width="stretch", hide_index=True)
            counts = core.sensitivity_summary(fields)
            if counts:
                summary = " · ".join("%s: %d" % (core.SENSITIVITY[kind]["label"], count)
                                     for kind, count in counts.items())
                st.warning("В документе значимые значения — %s. За пределы контура такое выносить "
                           "нельзя без обезличивания (152-ФЗ, ст. 3, п. 9)." % summary)
        else:
            st.info("Полей правилами не нашлось. Ниже — текст, который прочитала система.")

        if result["checks"]:
            st.markdown("### Сверка кодов по классификаторам")
            st.dataframe([{"Код": item["code"], "Значение": item["value"],
                           "Проверка": item["verdict"],
                           "Как проверено": "арифметика" if item["reliable"] else "формат",
                           "Смысл": item["meaning"]} for item in result["checks"]],
                         width="stretch", hide_index=True)

        if result["abbreviations"]:
            st.markdown("### Сокращения в документе")
            for key in result["abbreviations"]:
                st.markdown("- **%s** — %s" % (key, glossary.tooltip(key)))

        with st.expander("Что прочитано с документа (%d знаков, %d цифр)"
                         % (len(result["text"]),
                            sum(1 for symbol in result["text"] if symbol.isdigit()))):
            st.code(result["text"][:4000] or "текст не распознан")

        act = act_service.build_act(fields, name, masks)
        st.download_button("Скачать черновик акта (TXT)", act,
                           file_name="act.txt", mime="text/plain")

    with right:
        working_docs = [doc for doc in docs if doc.get("status") == doc_tray.ACTIVE]
        pos = next((i for i, doc in enumerate(working_docs)
                    if doc["id"] == active["id"]), 0)
        nav_left, nav_right = st.columns(2)
        if nav_left.button("←", key="doc_prev", width="stretch",
                           disabled=len(working_docs) < 2, help="Предыдущий документ"):
            st.session_state["doc_active"] = working_docs[(pos - 1) % len(working_docs)]["id"]
            st.rerun()
        if nav_right.button("→", key="doc_next", width="stretch",
                            disabled=len(working_docs) < 2, help="Следующий документ"):
            st.session_state["doc_active"] = working_docs[(pos + 1) % len(working_docs)]["id"]
            st.rerun()
        st.markdown("### Оригинал документа")
        if image is None:
            st.info("Показан текст без картинки: для вставленного текста и примера "
                    "оригинала нет.")
        else:
            loupe_viewer(image, height=760)

    grid = result.get("table")
    if grid:
        st.divider()
        st.markdown("### Таблица: %d строк × %d столбцов" % (grid["rows"], grid["cols"]))
        st.caption("Сетка найдена на снимке. Пустые клетки показаны пустыми — так колонки "
                   "не съезжают. Проверьте числа глазами: распознавание не правило расчёта.")
        st.table(grid["cells"])
        st.download_button("Скачать таблицу в CSV (Excel)",
                           table_grid.as_csv(grid).encode("utf-8-sig"),
                           file_name="таблица.csv", mime="text/csv")


@st.cache_data(show_spinner=False)
def law_page_png(file_name, number, width):
    """Лист скана картинкой — с запоминанием, чтобы листать без задержки."""
    import io as _io             # noqa: PLC0415

    from PIL import Image as _Image   # noqa: PLC0415

    entry = laws.entry_by_file(file_name)
    if entry is None:
        return b""
    picture = laws.page_image(entry, number=number, width=width)
    buffer = _io.BytesIO()
    _Image.fromarray(picture).save(buffer, format="PNG")
    return buffer.getvalue()


@st.cache_data(show_spinner=False)
def law_card_png(file_name, width=260):
    """Маленькая карточка закона (первый лист скана) — для сетки."""
    import io as _io             # noqa: PLC0415

    from PIL import Image as _Image   # noqa: PLC0415

    entry = laws.entry_by_file(file_name)
    if entry is None or entry["kind"] != "pdf":
        return b""
    picture = laws.first_page(entry, width=width)
    buffer = _io.BytesIO()
    _Image.fromarray(picture).save(buffer, format="PNG")
    return buffer.getvalue()



def current_law():
    """Какой закон открыт — берём из адреса страницы (?law=файл)."""
    try:
        value = st.query_params.get("law", "")
    except Exception:      # noqa: BLE001
        return ""
    if isinstance(value, list):
        value = value[0] if value else ""
    return value or ""


def close_law():
    """Вернуться к списку законов: убрать ?law= и открыть вкладку «Вопрос по законам»."""
    try:
        st.query_params.clear()
    except Exception:      # noqa: BLE001
        pass
    st.session_state["open_law"] = ""
    st.session_state["law_page"] = 1
    st.session_state["law_anchor"] = 0
    st.session_state["вкладка_законы"] = True      # по возвращении — сразу к списку законов
    st.rerun()


CARD_WIDTH = 262
CARD_HEIGHT = 370
CARD_GAP = 14
CARD_COLUMNS = 5


CARD_STYLE = """
<style>
 .lawgrid { display: flex; flex-wrap: wrap; justify-content: center; align-items: stretch;
   gap: gap_px; margin: 10px auto 18px auto; max-width: 1366px; }
 .lawgrid a { text-decoration: none; color: inherit; display: block; }
 .lawcard { box-sizing: border-box; width: width_px; height: height_px; background: #ffffff;
   border: 1px solid #c7d3e2; border-radius: 12px; padding: 8px; display: flex;
   flex-direction: column; justify-content: space-between;
   box-shadow: 0 2px 8px rgba(20,40,80,.08); font-family: "Segoe UI", Arial, sans-serif;
   transition: box-shadow .15s, transform .15s; }
 .lawcard:hover { box-shadow: 0 6px 16px rgba(20,40,80,.16); transform: translateY(-2px); }
 .lawcard-blank { flex: 1; border: 1px double #98a7b8; border-radius: 6px; padding: 8px 6px;
   display: flex; flex-direction: column; align-items: center; text-align: center;
   background: #fffdf8; }
 .lawcard-emblem { width: 44px; height: 52px; background-image: url("emblem_url");
   background-size: contain; background-repeat: no-repeat; background-position: center; }
 .lawcard-flag { width: 40px; height: 27px; margin: 7px 0 9px; border: 1px solid #c2cad4; }
 .lawcard-flag i { display: block; height: 33.33%; }
 .lawcard-flag i:nth-child(1) { background: #ffffff; }
 .lawcard-flag i:nth-child(2) { background: #0039a6; }
 .lawcard-flag i:nth-child(3) { background: #d52b1e; }
 .lawcard-issuer { font-size: 12px; letter-spacing: .05em; text-transform: uppercase;
   color: #24313f; line-height: 1.3; }
 .lawcard-rule { width: 54%; border-top: 1px solid #24313f; margin: 5px 0 6px; }
 .lawcard-type { font-size: 18px; font-weight: 700; letter-spacing: .12em; }
 .lawcard-date { font-size: 14px; color: #33404e; margin: 3px 0 5px; }
 .lawcard-name { font-size: 19px; font-weight: 700; line-height: 1.25; color: #15233a; }
 .lawcard-topic { font-size: 12px; color: #6b7785; margin-top: 4px; line-height: 1.3; }
 .lawcard-foot { font-size: 13px; color: #7b8794; margin-top: 7px; line-height: 1.35; }
 .lawcard-open { color: #1f5f9e; font-weight: 700; font-size: 14px; }
 .lawcard-name { display: -webkit-box; -webkit-line-clamp: 3; -webkit-box-orient: vertical;
   overflow: hidden; }
 .lawcard-issuer { display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical;
   overflow: hidden; }
 .lawcard-topic { display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical;
   overflow: hidden; }
</style>
"""


def law_card_html(entry, records, thumbnail=b""):
    """Маленький титульный лист закона: герб, флаг, вид, дата, название крупно."""
    import html as _html          # noqa: PLC0415

    model = laws.details(entry)
    issuer = ""
    for name, value in model["rows"]:
        if name == "Кем принят (издан)" and value and "не указано" not in value:
            issuer = value.split(" 20")[0][:44]
            break
    issuer = issuer or "Российская Федерация"
    doc_type = (model["doc_type"] or "Документ").upper()
    number = model["number"] or "б/н"
    date = model["date"] or ""
    dateline = ("от %s № %s" % (date, number)) if date else ("№ %s" % number)
    clauses = entry["clause_count"]
    pages = laws.page_count(entry)
    measure = ("%d листов" % pages) if pages else ("%d строк"
                                                   % laws.text_size(entry)["lines"])
    return """
<a href="?law=%(file_name)s" target="_self">
  <div class="lawcard">
    <div class="lawcard-blank">
      <div class="lawcard-emblem"></div>
      <div class="lawcard-flag"><i></i><i></i><i></i></div>
      <div class="lawcard-issuer">%(issuer_text)s</div>
      <div class="lawcard-rule"></div>
      <div class="lawcard-type">%(doctype_text)s</div>
      <div class="lawcard-date">%(dateline_text)s</div>
      <div class="lawcard-name">%(short_text)s</div>
      <div class="lawcard-topic">%(topic_text)s</div>
    </div>
    <div class="lawcard-foot">%(clauses_text)d пункт(ов) · %(measure_text)s<br>
      <span class="lawcard-open">открыть документ →</span></div>
  </div>
</a>""" % {"file_name": _html.escape(entry["file"]),
            "issuer_text": _html.escape(issuer),
            "doctype_text": _html.escape(doc_type),
            "dateline_text": _html.escape(dateline),
            "short_text": _html.escape(laws.short_name(entry)),
            "topic_text": _html.escape(entry.get("topic", "")),
            "clauses_text": clauses, "measure_text": measure}


def scan_card_png(file_name, width=260):
    """Первый лист любого скана из комплекта — даже если скан не отдельный закон."""
    import io as _io             # noqa: PLC0415

    from PIL import Image as _Image   # noqa: PLC0415

    try:
        picture = laws.page_image({"file": file_name, "kind": "pdf"}, number=1, width=width)
    except Exception:      # noqa: BLE001
        return b""
    buffer = _io.BytesIO()
    _Image.fromarray(picture).save(buffer, format="PNG")
    return buffer.getvalue()


def law_thumbnail_png(entry):
    """Первый лист скана, если скан есть в комплекте."""
    file_name = entry.get("scan") or (entry["file"] if entry["kind"] == "pdf" else "")
    if not file_name:
        return b""
    return scan_card_png(file_name)


LAW_TITLE_TEMPLATE = """<!DOCTYPE html><html lang="ru"><head><meta charset="utf-8">
<title>__LABEL__</title>
<style>
 html, body { height:100%; margin:0; background:#e9edf2;
              font-family:"PT Serif","Times New Roman",Georgia,serif; color:#101820; }
 .frame { max-width:720px; margin:14px auto 24px; background:#fffdf8; border:6px double #2b3a4a;
          padding:26px 34px 22px; text-align:center; }
 .emblem { width:118px; height:auto; display:block; margin:0 auto 10px; }
 .emblem-box { border:1px solid #c8cecf; display:inline-block; padding:8px 14px; }
 .issuer { font-size:13px; letter-spacing:.06em; text-transform:uppercase; line-height:1.35;
           margin:0 0 10px; }
 .rule { border:0; border-top:1px solid #2b3a4a; margin:10px auto 12px; width:60%; }
 .doctype { font-size:26px; font-weight:700; letter-spacing:.14em; margin:6px 0 2px; }
 .date-line { font-size:15px; margin:0 0 14px; }
 .title { font-size:17px; font-weight:700; text-transform:uppercase; line-height:1.4;
          margin:0 0 10px; }
 .revision { font-size:14px; color:#3d4a58; margin:0 0 12px; }
 .adopted { font-size:13px; color:#3d4a58; margin:0 0 12px; line-height:1.4; }
 .footer { font-size:11px; color:#6b7785; border-top:1px solid #c8cecf; padding-top:8px;
           margin-top:14px; line-height:1.4; font-family:"Segoe UI",Arial,sans-serif; }
</style></head><body>
<div class="frame">
  <div class="emblem-box">__EMBLEM__</div>
  <div class="issuer">__ISSUER__</div>
  <hr class="rule">
  <div class="doctype">__DOCTYPE__</div>
  <div class="date-line">__DATELINE__</div>
  <div class="title">__TITLE__</div>
  <div class="revision">__REVISION__</div>
  <div class="adopted">__ADOPTED__</div>
  <div class="footer">Титульный лист собран программой «Нейросотрудникѣ» по официальному тексту
    документа, который лежит в комплекте (файл __FILE__). Ниже — сам документ, оглавление,
    печатные формы и реквизиты.</div>
</div>
</body></html>"""


def law_title_page(entry, model):
    """Титульный лист: герб в рамке, издатель, вид документа, дата, название."""
    import html as _html         # noqa: PLC0415

    emblem_url = laws.emblem_data_url()
    emblem = ('<img class="emblem" src="%s" alt="Государственный герб Российской Федерации">'
              % emblem_url) if emblem_url else ""
    issuer = _html.escape(model["issuer"] or "Российская Федерация")
    doc_type = _html.escape((model["doc_type"] or "Документ").upper())
    number = _html.escape(model["number"] or "б/н")
    date = _html.escape(model["date"] or "")
    dateline = ("от %s г. № %s" % (date, number)) if date else ("№ %s" % number)
    title = _html.escape(model["title"] or entry["label"])
    revision = ("в редакции от %s г." % _html.escape(model["revision"])
                if model["revision"] else "")
    adopted = ""
    for name, value in model["rows"]:
        if name == "Кем принят (издан)" and value and "не указано" not in value \
                and ("Думой" in value or "Советом Федерации" in value):
            adopted = "Принят: " + _html.escape(value)
    return (LAW_TITLE_TEMPLATE
            .replace("__LABEL__", _html.escape(entry["label"]))
            .replace("__EMBLEM__", emblem)
            .replace("__ISSUER__", issuer)
            .replace("__DOCTYPE__", doc_type)
            .replace("__DATELINE__", dateline)
            .replace("__TITLE__", title)
            .replace("__REVISION__", revision)
            .replace("__ADOPTED__", adopted)
            .replace("__FILE__", _html.escape(entry["file"])))


def show_page(page, height):
    """Показать собранную страницу (страница открывается своей кнопкой, если нужно)."""
    if hasattr(st, "iframe"):
        st.iframe(page, height=height)
    else:
        import streamlit.components.v1 as components      # noqa: PLC0415

        components.html(page, height=height, scrolling=True)



def laws_grid(records):
    """Сетка маленьких титульных листов: по пять в ряд, ровные промежутки."""
    catalog_items = laws.catalog(records)
    used = [item for item in catalog_items if item["clause_count"]]
    total_clauses = sum(item["clause_count"] for item in used)
    st.markdown("**Поиск идёт по %d законам и %d пунктам базы.** Нажмите на титульный лист — "
                "сразу откроется страница этого закона." % (len(used), total_clauses))
    cards = "".join(law_card_html(item, records) for item in catalog_items)
    style = (CARD_STYLE
             .replace("repeat_count", str(CARD_COLUMNS))
             .replace("width_px", "%dpx" % CARD_WIDTH)
             .replace("gap_px", "%dpx" % CARD_GAP)
             .replace("height_px", "%dpx" % CARD_HEIGHT)
             .replace("emblem_url", laws.emblem_data_url() or ""))
    st.markdown(style, unsafe_allow_html=True)
    st.markdown('<div class="lawgrid">%s</div>' % cards, unsafe_allow_html=True)

@st.cache_data(show_spinner=False, max_entries=60)
def blank_pdf(file_name, number):
    """PDF одного бланка (сборка запоминается: второй раз не пересобираем)."""
    entry = next((record_2 for record_2 in laws.CATALOG if record_2["file"] == file_name), None)
    return blanks.single_pdf(entry, number) if entry else None


@st.cache_data(show_spinner=False, max_entries=60)
def blank_html(file_name, number):
    """Чистый HTML одного бланка — без панелей и служебных фраз."""
    entry = next((record_2 for record_2 in laws.CATALOG if record_2["file"] == file_name), None)
    return blanks.single_html(entry, number) if entry else ""


@st.cache_data(show_spinner=False, max_entries=20)
def blank_all_html(file_name):
    """Все приложения одного закона одним файлом."""
    entry = next((record_2 for record_2 in laws.CATALOG if record_2["file"] == file_name), None)
    return blanks.all_html(entry) if entry else ""


def render_law_reader(item, model):
    """Показать закон в читалке: оглавление слева, текст, сведения справа.

    Возвращает True, если читалка собралась; иначе приложение покажет прежние блоки.
    """
    phrase = st.session_state.get("law_phrase", "")
    try:
        page = reader.reader_page(item, model, phrase,
                                  int(st.session_state.get("law_font", 16)))
    except Exception as problem:      # noqa: BLE001
        st.warning("Читалка не собралась (%s: %s). Ниже — обычный вид документа."
                   % (type(problem).__name__, problem))
        return False
    show_page(page, height=1000)
    return True


def laws_document(records):
    """Справочник одного закона: титульный лист, документ, содержание, формы, реквизиты."""
    file_name = current_law() or st.session_state.get("open_law", "")
    item = next((entry for entry in laws.catalog(records) if entry["file"] == file_name), None)
    if item is None:
        st.session_state["open_law"] = ""
        return

    model = laws.details(item)
    head_left, head_right = st.columns([3, 1])
    with head_left:
        st.markdown("### %s" % item["label"])
        st.caption("Пункты в базе: %s · файл: %s"
                   % (laws.clauses_text(item, records) or "нет", item["file"]))
    with head_right:
        if st.button("← Ко всем законам", width="stretch"):
            close_law()

    # 1. титульный лист
    st.markdown("#### Титульный лист")
    show_page(title_page.title_page(item, model), height=1180)

    # 2. читалка: три колонки — оглавление, документ, сведения
    st.markdown("#### Документ")
    st.caption("Слева оглавление, справа реквизиты и печатные формы, сверху — поиск по "
               "документу и размер шрифта. В сканах таблицы, схемы и подписи видны как листы.")
    reader_ready = render_law_reader(item, model)

    phrase = st.session_state.get("law_phrase", "")
    if item.get("scan"):
        with st.expander("Скан документа — листы как в бумаге (таблицы, схемы, подписи)"):
            st.caption(item.get("scan_note", ""))
            laws_scanned_document(
                {"file": item["scan"], "kind": "pdf",
                 "path": laws.path_of({"file": item["scan"]}), "exists": True}, phrase)

    # 3. содержание — нужно только если читалка не собралась
    if not reader_ready:
        contents_items = laws.contents(item, 40)
        st.markdown("#### Содержание")
        if contents_items:
            st.caption("Нажмите на строку — документ откроется на этом месте.")
            for number, piece in enumerate(contents_items, 1):
                where = ("лист %d" % piece["position"]) if piece["is_page"] else (
                    "строка %d" % piece["position"])
                if st.button("%s · %s" % (where, piece["title"][:88]),
                             key="go_section_%s_%d" % (item["file"], number),
                             width="stretch"):
                    if piece["is_page"]:
                        st.session_state["law_page"] = piece["position"]
                    else:
                        st.session_state["law_anchor"] = piece["position"]
                    st.rerun()
        else:
            st.caption("Заголовки в этом документе не распознались — листайте документ.")

    # 4. бланки и таблицы приложений — свои листы A4, без чужих сайтов и рекламы
    st.markdown("#### Бланки и таблицы приложений")
    try:
        stats = blanks.appendices_count(item)
        appendices = blanks.appendix_list(item)
    except Exception as problem:      # noqa: BLE001
        stats, appendices = {"appendix_count": 0, "with_tables": 0}, []
        st.warning("Бланки не собрались (%s: %s)." % (type(problem).__name__, problem))
    st.caption("Приложений: %d · из них с таблицами: %d. Каждое приложение — лист A4 с рамкой, "
               "шапкой и клетками. Пустые строки в журналах помечены словом «бланк». "
               "Внешних ссылок нет: ничего не открывается наружу."
               % (stats["appendix_count"], stats["with_tables"]))
    if appendices:
        # выбор одного бланка: скачивается ровно то, что выбрано
        labels = ["№ %s — %s%s" % (record_2["number"], record_2["title"],
                                    "" if record_2["has_table"] else " (текст, без таблицы)")
                   for record_2 in appendices]
        chosen_2 = st.selectbox("Какой бланк нужен", range(len(appendices)),
                              format_func=lambda number_2: labels[number_2],
                              key="blank_choose_%s" % item["file"])
        number_2 = appendices[chosen_2]["number"]
        ready_pdf = blank_pdf(item["file"], number_2)
        if ready_pdf:
            st.download_button("Скачать выбранный бланк (PDF) — приложение № %s" % number_2,
                               ready_pdf,
                               file_name=blanks.file_name(item, number_2, "pdf"),
                               mime="application/pdf", type="primary",
                               width="stretch",
                               key="blank_pdf_%s_%s" % (item["file"], number_2))
        else:
            st.download_button("Скачать выбранный бланк (HTML) — приложение № %s" % number_2,
                               blank_html(item["file"], number_2),
                               file_name=blanks.file_name(item, number_2, "html"),
                               mime="text/html", type="primary", width="stretch",
                               key="blank_html_%s_%s" % (item["file"], number_2))
        with st.expander("Другие варианты скачивания"):
            st.caption("PDF и HTML — один и тот же лист, на бумаге они не различаются. PDF удобнее: "
                       "открывается сразу и печатается без браузера. HTML нужен, если PDF почему-то "
                       "не собрался.")
            two, three = st.columns(2)
            with two:
                st.download_button("Этот же бланк в HTML", blank_html(item["file"], number_2),
                                   file_name=blanks.file_name(item, number_2, "html"),
                                   mime="text/html", width="stretch",
                                   key="blank_html2_%s_%s" % (item["file"], number_2))
            with three:
                st.download_button("Все %d приложений сразу" % len(appendices),
                                   blank_all_html(item["file"]),
                                   file_name="%s — приложения.html" % item.get("short", "документ"),
                                   mime="text/html", width="stretch",
                                   key="blank_all_%s" % item["file"])
        st.caption("В скачанном файле только сам бланк: номер приложения, заголовок, таблица, "
                   "примечания. Служебных фраз и панелей там нет. Ниже — выбранный лист.")
        show_page(blanks.one_page(item, number_2), height=1180)
    else:
        st.info("В комплекте этого документа приложений нет — таблицы идут внутри текста, "
                "их видно в читалке выше.")

    # 5. техническая часть — в конце, как в справочнике
    if not reader_ready:
        st.markdown("#### Реквизиты документа")
        st.dataframe([{"Показатель": name, "Значение": value} for name, value in model["rows"]],
                     width="stretch", hide_index=True)
    else:
        st.markdown("#### Реквизиты документа")
        st.caption("Показаны в правой колонке читалки: вид, номер, редакция, статус, публикация, "
                   "актуальность.")
    sources = [value for name, value in model["rows"] if name == "Источник текста"]
    if sources and sources[0].startswith("http"):
        st.markdown("Официальный текст-источник: [%s](%s)" % (sources[0], sources[0]))
    with st.expander("Скачать файл из комплекта"):
        if item["exists"]:
            with open(item["path"], "rb") as handle:
                payload = handle.read()
            st.download_button("скачать %s (%s)"
                               % (item["file"], size_text(len(payload))), payload,
                               file_name=item["file"],
                               mime="application/pdf" if item["kind"] == "pdf" else "text/plain")
        st.caption("Файл лежит рядом с программой: `data/laws/%s`." % item["file"])


@st.cache_data(show_spinner=False)
def law_page_highlights(file_name, number, width, phrase):
    """Рамки найденных слов на листе скана — чтобы поиск был видно, а не только «найдено»."""
    if not phrase.strip():
        return []
    import pymupdf                            # noqa: PLC0415

    entry = {"file": file_name, "kind": "pdf"}
    document = pymupdf.open(laws.path_of(entry))
    try:
        number = min(max(1, number), document.page_count)
        sheet = document[number - 1]
        zoom = width / max(1.0, sheet.rect.width)
        found = sheet.search_for(phrase)
        return [[rect.x0 * zoom, rect.y0 * zoom, rect.x1 * zoom, rect.y1 * zoom]
                for rect in found]
    except Exception:      # noqa: BLE001
        return []
    finally:
        document.close()


def laws_scanned_document(item, phrase=""):
    """Скан: лист за листом с лупой, подсветкой найденного и скачиванием."""
    total = laws.page_count(item)
    page = int(st.session_state.get("law_page", 1))
    page = min(max(1, page), max(1, total))

    navigation = st.columns([1, 2, 1, 2])
    with navigation[0]:
        if st.button("◀ лист назад", width="stretch", disabled=page <= 1):
            st.session_state["law_page"] = page - 1
            st.rerun()
    with navigation[1]:
        chosen = st.number_input("лист", min_value=1, max_value=max(1, total), value=page,
                                 step=1, label_visibility="collapsed")
        if int(chosen) != page:
            st.session_state["law_page"] = int(chosen)
            st.rerun()
    with navigation[2]:
        if st.button("лист вперёд ▶", width="stretch", disabled=page >= total):
            st.session_state["law_page"] = page + 1
            st.rerun()
    with navigation[3]:
        if item["exists"]:
            with open(item["path"], "rb") as handle:
                st.download_button("скачать весь документ (PDF)", handle.read(),
                                   file_name=item["file"], mime="application/pdf",
                                   width="stretch")

    width = 1400
    payload = law_page_png(item["file"], page, width)
    if not payload:
        st.warning("Файл закона не найден рядом с программой: %s" % item["file"])
        return
    import cv2                     # noqa: PLC0415
    import numpy as np             # noqa: PLC0415

    page_image = cv2.imdecode(np.frombuffer(payload, dtype=np.uint8), cv2.IMREAD_COLOR)
    marks = law_page_highlights(item["file"], page, width, phrase)
    for left, top, right, bottom in marks:
        cv2.rectangle(page_image, (int(left), int(top)), (int(right), int(bottom)),
                      (0, 200, 255), 3)
    caption = "Лист %d из %d" % (page, total)
    if phrase.strip():
        caption += (" · найдено на этом листе: %d" % len(marks)) if marks else \
                   " · на этом листе совпадений нет"
    st.caption(caption + " · «Лупа» увеличивает, «Открыть в новой вкладке» — "
               "отдельная страница со всеми инструментами.")
    loupe_viewer(page_image, height=760)


@st.cache_data(show_spinner=False)
def base_verification():
    """Сверка цитат базы с официальными текстами — считается при запуске и запоминается."""
    try:
        return check_base.verify()
    except Exception as problem:      # noqa: BLE001
        return {"total": 0, "exact": 0, "mismatches": [],
                "error": "%s: %s" % (type(problem).__name__, problem)}


def source_lines():
    """Две короткие строки о достоверности: сверка цитат и свежесть редакций."""
    result = base_verification()
    actuality = laws.actuality_summary()
    left, right = st.columns(2)
    with left:
        if result.get("error"):
            st.warning("Сверка базы не выполнилась: %s" % result["error"])
        elif result["total"] and result["exact"] == result["total"]:
            st.success("База сверена с официальными текстами: все %d цитат дословно."
                       % result["total"])
        elif result["total"]:
            st.error("Сверка базы: дословно %d из %d. Расхождения смотрите ниже."
                     % (result["exact"], result["total"]))
        else:
            st.info("База пуста — сверять нечего.")
    with right:
        if actuality["possible"] and actuality["ok"] == actuality["possible"]:
            st.success("Редакции законов проверены %s: актуальны все %d."
                       % (actuality["checked"], actuality["possible"]))
        elif actuality["possible"]:
            st.warning("Редакции проверены %s: актуальны %d из %d. Проверьте отмеченные."
                       % (actuality["checked"], actuality["ok"], actuality["possible"]))
        else:
            st.info("Свежесть редакций ещё не проверялась: запустите проверку по правовым базам.")
    if result["mismatches"]:
        with st.expander("Что не совпало с официальным текстом (%d)"
                         % len(result["mismatches"])):
            for item in result["mismatches"]:
                st.markdown("* **№%d, %s, %s** — %s, сходство %.3f"
                            % (item["number"], item["document"], item["clause"],
                               item["reason"], item.get("similarity", 0)))
                if item.get("in_base"):
                    st.code("в базе:   " + item["in_base"])
                    st.code("в законе: " + item.get("in_law", ""))


def tab_laws():
    st.subheader("Вопрос по законам")
    records = core.load_base()

    if current_law() or st.session_state.get("open_law"):
        laws_document(records)
        return

    laws_grid(records)
    st.divider()
    source_lines()
    st.divider()

    connected = engine_available()
    if not connected:
        st.info(
            "**Ответ модели здесь недоступен — по технической причине.** Движок Ollama работает "
            "только на обычном компьютере: ему нужен локальный порт 11434 и файлы моделей "
            "на диске (несколько гигабайт). На облачном сервере Streamlit ни того, ни другого нет, "
            "поэтому модель здесь не отвечает — это не сбой приложения.\n\n"
            "**Что работает и так:** поиск по базе знаний, найденные пункты со ссылками, "
            "проверка кодов, чтение документов и законы целиком.\n\n"
            "**Чтобы получить ответ модели:** запустите приложение у себя "
            "(`streamlit run app.py`) — тогда Ollama подключится автоматически.")
    question = st.text_input("Ваш вопрос", value=QUESTION_EXAMPLES[0])
    st.caption("Примеры: " + " · ".join(QUESTION_EXAMPLES[1:4]))

    if not st.button("Спросить", type="primary"):
        return
    if not connected:
        with st.spinner("Ищу по базе знаний…"):
            matches = core.search_base(question, records) if records else []
        if not matches:
            st.warning("В базе ничего похожего не нашлось — переформулируйте вопрос своими словами.")
            return
        if matches[0].get("overlap", 1.0) < 0.35:
            st.warning("Совпадение слабое: похоже, в базе нет пункта прямо про это. "
                       "Показываю ближайшее — попробуйте слова из закона "
                       "(например «начисление», «перерасчёт») или откройте закон целиком ниже.")
        st.markdown("**Найдено в базе** (поиск по словам, без модели):")
        for item in matches:
            matched = item.get("matched") or []
            reason = (" · совпало: " + ", ".join(matched)) if matched else " · совпадений нет"
            st.markdown("- **%s, %s** — %s%s" % (item["document"], item["clause"],
                                                 item["text"][:240], reason))
        return
    try:
        with st.spinner("Ищу в базе и спрашиваю модель…"):
            result = core.answer_by_laws(question)
    except Exception as problem:      # noqa: BLE001 — движок мог отключиться посреди работы
        st.error("Модель перестала отвечать посреди работы (%s). Показываю найденное "
                 "в базе — это не потеря работы." % type(problem).__name__)
        for item in core.search_base(question, records):
            st.markdown("- **%s, %s** — %s" % (item["document"], item["clause"],
                                               item["text"][:240]))
        return
    st.caption("**Черновик. Требует проверки сотрудником.**")
    if result["refusal"]:
        st.warning("В БАЗЕ НЕТ ОТВЕТА — это честный отказ. Система не стала придумывать. "
                   "Что ответила модель: %s" % result["answer"])
    else:
        st.markdown("**Ответ:** %s" % result["answer"])
        st.markdown("**Источник:** %s" % (result["source"] or "(модель не назвала пункт)"))
    st.markdown("**Проверка кодом:** ссылка на пункт — %s · чисел вне базы — %d"
                % ("да" if result["source_ok"] else "НЕТ", len(result["numbers_outside"])))
    if not result["refusal"]:
        for label, key in (("Короткий заголовок", "short_title"),
                           ("Ключевые слова", "keywords")):
            item = result.get(key) or {}
            if item.get("text"):
                st.markdown("**%s:** %s" % (label, item["text"]))
            elif item.get("error"):
                st.caption("%s: %s" % (label, item["error"]))
        st.caption("Дополнительные вызовы модели — только формулировки; "
                   "новые числа и ссылку проверяет код.")
    with st.expander("Что найдено в базе"):
        for item in result["matches"]:
            st.markdown("- **%s, %s** — %s" % (item["document"], item["clause"],
                                               item["text"][:240]))


def abbreviation_counts(entries):
    """Сколько сокращений кириллицей, сколько латиницей, сколько всего."""
    import re                        # noqa: PLC0415

    cyrillic = sum(1 for key, _ in entries if re.search(r"[А-Яа-яЁё]", key))
    return cyrillic, len(entries) - cyrillic, len(entries)


def tab_glossary():
    try:
        entries = glossary.list_all()
    except Exception as problem:      # noqa: BLE001
        st.subheader("Библиотека сокращений")
        st.warning("Библиотека сокращений не прочиталась (%s: %s). Файл данных: %s"
                   % (type(problem).__name__, problem, os.path.basename(glossary.DEFAULT_PATH)))
        return
    if not entries:
        st.subheader("Библиотека сокращений")
        st.info("Библиотека пуста: файл сокращений не найден рядом с программой.")
        return

    cyrillic, latin, total = abbreviation_counts(entries)
    st.subheader("Библиотека сокращений — сейчас %d (кириллицей %d · латиницей %d)"
                 % (total, cyrillic, latin))
    st.caption("Всего записей: %d · кириллицей: %d · латиницей: %d · свои значения "
               "добавляются ниже и не затирают прежние." % (total, cyrillic, latin))
    query = st.text_input("Поиск по сокращению или названию", "")
    rows = []
    for key, entry in entries:
        haystack = " ".join([key, entry.get("full", ""), entry.get("note", "")]).lower()
        if query and query.lower() not in haystack:
            continue
        rows.append({"Сокращение": key, "Полное название": entry.get("full", ""),
                     "Латиницей": entry.get("latin", "—"),
                     "Читается": entry.get("spoken", "—"),
                     "Свои значения": "; ".join(item.get("meaning", "")
                                                for item in entry.get("variants", [])) or "—",
                     "Источник": entry.get("source", "")})
    st.dataframe(rows, width="stretch", hide_index=True)

    with st.form("add_abbreviation"):
        st.markdown("**Добавить своё значение** (прежние не затираются)")
        key = st.text_input("Сокращение", placeholder="например ОКУД")
        meaning = st.text_input("Что оно значит для вас")
        author = st.text_input("Кто добавляет", value="пользователь")
        if st.form_submit_button("Добавить"):
            st.success(glossary.add_variant(key, meaning, author))


def app_root():
    """Папка приложения — от неё считаем объём."""
    return os.path.dirname(os.path.abspath(__file__))


def size_text(bytes_count):
    """Байты в читаемую подпись."""
    if bytes_count >= 1048576:
        return "%.1f МБ" % (bytes_count / 1048576.0)
    if bytes_count >= 1024:
        return "%.0f КБ" % (bytes_count / 1024.0)
    return "%d байт" % bytes_count


def folder_facts():
    """Файлы, папки и объём приложения — считается при каждом запуске."""
    facts = {"files": 0, "folders": 1, "bytes": 0, "by_kind": {}}
    for current, subdirs, names in os.walk(app_root()):
        subdirs[:] = [name for name in subdirs if name not in ("__pycache__", ".git")]
        if current != app_root():
            facts["folders"] += 1
        for name in names:
            if name.endswith(".pyc"):
                continue
            full = os.path.join(current, name)
            try:
                size = os.path.getsize(full)
            except OSError:
                continue
            facts["files"] += 1
            facts["bytes"] += size
            kind = name.rsplit(".", 1)[-1].lower() if "." in name else "прочее"
            facts["by_kind"][kind] = facts["by_kind"].get(kind, 0) + size
    return facts


def code_facts():
    """Модули, строки, функции — по разбору файлов, без ручных чисел."""
    import ast                       # noqa: PLC0415

    facts = {"modules": 0, "lines": 0, "functions": 0, "biggest": ("", 0)}
    for name in sorted(os.listdir(app_root())):
        if not name.endswith(".py"):
            continue
        path = os.path.join(app_root(), name)
        with open(path, encoding="utf-8", errors="replace") as handle:
            text = handle.read()
        facts["modules"] += 1
        lines = text.count("\n") + 1
        facts["lines"] += lines
        try:
            tree = ast.parse(text)
            facts["functions"] += sum(1 for node in ast.walk(tree)
                                      if isinstance(node, ast.FunctionDef))
        except SyntaxError:
            pass
        if lines > facts["biggest"][1]:
            facts["biggest"] = (name, lines)
    return facts


DISTRIBUTION_NAMES = {"cv2": "opencv-python-headless", "PIL": "pillow", "zxingcpp": "zxing-cpp",
                      "pymupdf": "pymupdf", "numpy": "numpy", "streamlit": "streamlit"}


def version_of(module_name):
    """Версия пакета или честное «не установлен»."""
    try:
        module = importlib.import_module(module_name)
    except Exception:      # noqa: BLE001
        return "не установлен"
    version = getattr(module, "__version__", "")
    if not version:
        try:
            import importlib.metadata as metadata      # noqa: PLC0415

            version = metadata.version(DISTRIBUTION_NAMES.get(module_name, module_name))
        except Exception:      # noqa: BLE001
            version = "версия не сообщается"
    return str(version)


def requirements_lines():
    """Что нужно поставить — читаем из requirements.txt, а не пишем руками."""
    path = os.path.join(app_root(), "requirements.txt")
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8", errors="replace") as handle:
        return [line.strip() for line in handle if line.strip() and not line.startswith("#")]


def runs_in_cloud():
    """Запущены на чужом сервере (Streamlit Cloud) или у себя дома."""
    return os.path.isdir("/mount/src") or bool(os.environ.get("STREAMLIT_SHARING_MODE"))


def tab_about():
    st.subheader("О приложении")
    st.markdown(
        "**Нейросотрудникѣ** — помощник обслуживающей организации (УК, ТСЖ). Читает документы, "
        "достаёт поля правилами, сверяет сроки и коды с законами и справочниками, собирает "
        "проект акта.\n\n"
        "**Как устроено:** модель предлагает — правило решает. Модель читает и формулирует, "
        "а числа, сроки, проверку чисел и сборку акта делает код."
    )
    st.caption("Все числа ниже считаются при каждом запуске по самим файлам — после правок "
               "аннотация меняется сама, вручную ничего не переписываем.")

    folder = folder_facts()
    program = code_facts()
    records = core.load_base()
    try:
        abbreviation_total = len(glossary.list_all())
    except Exception:      # noqa: BLE001
        abbreviation_total = 0
    catalog_items = laws.catalog(records)
    law_pages = sum(laws.page_count(item) for item in catalog_items)
    okud_forms = len(codes.okud_codes()[0])

    st.markdown("### Достоверность базы знаний")
    verification = base_verification()
    actuality = laws.actuality_summary()
    checks = [
        {"Показатель": "Цитат в базе",
         "Значение": "%d" % verification.get("total", 0)},
        {"Показатель": "Совпадает с официальным текстом дословно",
         "Значение": "%d" % verification.get("exact", 0)},
        {"Показатель": "Расхождений",
         "Значение": "%d" % len(verification.get("mismatches", []))},
        {"Показатель": "Как сверяется",
         "Значение": "поиск цитаты в официальном тексте закона из комплекта, "
                     "с приведением типографики (ё, кавычки, «№»)"},
        {"Показатель": "Свежесть редакций проверена",
         "Значение": actuality["checked"] or "ещё не проверялась"},
        {"Показатель": "Редакций актуально",
         "Значение": "%d из %d" % (actuality["ok"], actuality["possible"])},
    ]
    st.dataframe(checks, width="stretch", hide_index=True)

    for item in verification.get("mismatches", []):
        st.error("Расхождение: №%d, %s, %s — %s"
                 % (item["number"], item["document"], item["clause"], item["reason"]))

    st.markdown("### Объём и состав")
    rows = [
        {"Показатель": "Файлов в приложении", "Значение": "%d" % folder["files"]},
        {"Показатель": "Папок (с корневой)", "Значение": "%d" % folder["folders"]},
        {"Показатель": "Общий объём на диске", "Значение": size_text(folder["bytes"])},
        {"Показатель": "Программных модулей (.py)", "Значение": "%d" % program["modules"]},
        {"Показатель": "Строк кода всего", "Значение": "%d (больше всех — %s, %d)"
         % (program["lines"], program["biggest"][0], program["biggest"][1])},
        {"Показатель": "Функций в коде", "Значение": "%d" % program["functions"]},
        {"Показатель": "Записей в базе знаний", "Значение": "%d из %d законов"
         % (len(records), len({record["document"] for record in records}))},
        {"Показатель": "Листов законов в комплекте", "Значение": "%d (у %d законов)"
         % (law_pages, len(catalog_items))},
        {"Показатель": "Сокращений в библиотеке", "Значение": "%d" % abbreviation_total},
        {"Показатель": "Форм ОКУД в справочнике", "Значение": "%d" % okud_forms},
    ]
    for kind, size in sorted(folder["by_kind"].items(), key=lambda pair: -pair[1]):
        rows.append({"Показатель": "Вес файлов .%s" % kind, "Значение": size_text(size)})
    st.dataframe(rows, width="stretch", hide_index=True)

    st.markdown("### Среда на этой машине")
    tesseract_ready = recognition.has_tesseract()
    tesseract_place = recognition.tesseract_path()
    engine_ready = engine_available()
    environment = [
        {"Что": "Где запущено", "Значение": "сервер Streamlit Cloud"
         if runs_in_cloud() else "свой компьютер (локальный запуск)"},
        {"Что": "Система", "Значение": "%s %s (%s)" % (platform.system(), platform.release(),
                                                       platform.machine())},
        {"Что": "Python", "Значение": platform.python_version()},
        {"Что": "Streamlit", "Значение": version_of("streamlit")},
        {"Что": "pymupdf (чтение PDF)", "Значение": version_of("pymupdf")},
        {"Что": "OpenCV (фото, QR)", "Значение": version_of("cv2")},
        {"Что": "zxing-cpp (QR и штрих-коды)", "Значение": version_of("zxingcpp")},
        {"Что": "NumPy", "Значение": version_of("numpy")},
        {"Что": "Pillow (картинки)", "Значение": version_of("PIL")},
        {"Что": "Тесеракт (текст с фото)",
         "Значение": ("есть: " + tesseract_place) if tesseract_ready
         else "нет — фото на этом сервере не читается"},
        {"Что": "Ollama (ответы по законам)",
         "Значение": ("отвечает: %s · поиск %s" % (core.TEXT_MODEL, core.VECTOR_MODEL))
         if engine_ready else "не отвечает — текст базы показывается без ответа модели"},
    ]
    st.dataframe(environment, width="stretch", hide_index=True)

    st.markdown("### На каких машинах работает и что нужно установить")
    st.markdown(
        "* **Системы:** Windows 10/11 и Linux — приложение целиком на Python, ничего "
        "собирать не нужно.\n"
        "* **Проверено на:** Windows, Python %s, Streamlit %s — эта же сборка открыта "
        "на Streamlit Cloud.\n"
        "* **Пакеты** (ставятся одной командой из `requirements.txt`):\n" % (
            platform.python_version(), version_of("streamlit")))
    for line in requirements_lines():
        st.markdown("    * `%s`" % line)
    st.markdown(
        "* **Для текста с фото** нужен Тесеракт 5 с языком `rus`"
        " (на этом сервере: %s).\n"
        "* **Для ответов моделью** нужен локальный Ollama с моделями `%s` и `%s`; без него "
        "поиск по базе работает, ответа модели нет.\n"
        "* **Чего не нужно:** интернет во время работы, кроме загрузки пакетов и самого Ollama.\n"
        "* **Место на диске:** сам продукт занимает %s — столько же нужно свободным." % (
            "есть" if tesseract_ready else "нет", core.TEXT_MODEL, core.VECTOR_MODEL,
            size_text(folder["bytes"])))

    st.markdown("### Как запустить")
    st.code("pip install -r requirements.txt\nstreamlit run app.py", language="bash")
    st.caption("Нужен Python 3.10 или новее. Домашний запуск даёт фото, Тесеракт и ответы модели; "
               "серверный — только PDF с текстовым слоем и поиск по базе.")

    st.markdown("### Чего пока нет")
    st.markdown(
        "* годовых и месячных отчётов, сводки «что просрочено»;\n"
        "* распознавания рукописного текста и голосового ввода;\n"
        "* отправки документов наружу — это делается только по вашему слову, а значимые "
        "значения (ПДн, секрет, оплата, API-ключ, идентификатор) помечаются цветом.")


# --------------------------------------------------------------------- карта сайта и роли
def current_page():
    """Ключ страницы из адреса: ?page=owner, ?page=tariffs и так далее."""
    try:
        value = st.query_params.get("page", "")
    except Exception:      # noqa: BLE001
        return ""
    if isinstance(value, list):
        value = value[0] if value else ""
    return value or ""


def go_to_page(key):
    """Перейти на страницу карты сайта без перезагрузки.

    Адрес очищается целиком: иначе остаются ?law= или ?page= прошлой страницы,
    и после клика человек возвращается туда же — кнопка «как будто не работает».
    """
    try:
        st.query_params.clear()
        if key != "home":
            st.query_params["page"] = key
    except Exception:      # noqa: BLE001
        st.session_state["страница"] = key
    st.rerun()


def page_owner():
    """Собственник: сколько обходится жильё и сходится ли квитанция."""
    st.subheader("Собственник: сколько обходится жильё")
    st.caption("Считает код, формулы — из ПП 354, приложение № 2. Тарифы берутся только из "
               "официальных таблиц (раздел «Тарифы и нормативы»), не из чужих сайтов.")
    tabs_2 = st.tabs(["Расчёт за месяц", "Квитанция по адресу",
                      "Сверка квитанции", "Две квитанции", "Заявление"])
    with tabs_2[0]:
        page_calc(short=True, prefix="owner")
    with tabs_2[1]:
        page_receipt_address()
    with tabs_2[2]:
        page_receipt_advocate()
    with tabs_2[3]:
        page_receipt_compare()
    with tabs_2[4]:
        page_claim()
    with st.expander("План развития"):
        st.markdown("* цифровой зеркальный отпечаток документа (сетка, 7.14);\n"
                    "* подставлять расхождение в заявление и печатать;\n"
                    "* считать перерасчёт за некачественную услугу по приложению № 1 "
                    "(в базе уже есть пункты 14 и 15);\n"
                    "* вести историю начислений по месяцам.")


def _rub(value):
    if value is None:
        return "—"
    return ("%.2f" % float(value)).replace(".", ",")


def page_receipt_address():
    """Квитанция по адресу — 7.15: параметры и тарифы → расчёт «как должно быть»."""
    st.markdown("**Квитанция по адресу — «как должно быть»**")
    st.caption("Тарифы — из официального реестра. Поставщик и вариант выбираются "
               "по вашей квитанции: привязки «адрес → котельная» в реестре нет. "
               "Нормативы вода/тепло/ТКО в реестре не хранятся — их вводит человек.")
    city = st.selectbox("Город", list(receipt_estimate.CITY_REGIONS),
                        key="owner_est_city")
    periods = receipt_estimate.period_options()
    period_value = st.selectbox("Период", periods, index=len(periods) - 1,
                                format_func=lambda item: item[0],
                                key="owner_est_period")
    address = st.text_input("Адрес (для подписи; город — выше)",
                            key="owner_est_address",
                            help="Адрес не выбирает поставщика: его нужно указать в услуге.")
    area = st.number_input("Площадь помещения, м²", min_value=0.0, max_value=100000.0,
                           value=0.0, step=0.1, key="owner_est_area")
    residents = st.number_input("Проживающих, чел.", min_value=0, max_value=100,
                                value=0, step=1, key="owner_est_residents")
    records = receipt_estimate.load_records()
    period = period_value[1]
    selections = []
    for spec in receipt_estimate.SERVICE_SPECS:
        service = spec["key"]
        groups = receipt_estimate.tariff_groups(records, city, service, period)
        with st.expander("%s · вариантов тарифа: %d" % (spec["label"], len(groups))):
            include = st.checkbox("Включить эту услугу", key="owner_est_on_" + service)
            if not include:
                continue
            if not groups:
                st.info("В официальном реестре нет тарифа для этого города и периода.")
                continue
            group_index = st.selectbox(
                "Поставщик / вариант", list(range(len(groups))), index=None,
                format_func=lambda index, items=groups: items[index]["label"],
                placeholder="выберите тариф", key="owner_est_group_" + service)
            if group_index is None:
                st.caption("Без выбранного тарифа строка не попадёт в расчёт.")
                continue
            group = groups[group_index]
            selection = {"service": service, "group": group}
            if spec["kind"] == "area":
                selection["mode"] = "area"
                selection["values"] = {}
                selections.append(selection)
                st.caption("Сумма = площадь × тариф; объём вводить не нужно.")
                continue
            mode = st.radio(
                "Способ", ["meter", "norm"], horizontal=True,
                format_func=lambda value: "по счётчику" if value == "meter"
                else "по нормативу", key="owner_est_mode_" + service)
            selection["mode"] = mode
            values = {}
            if spec["kind"] == "hot":
                if mode == "meter":
                    values["вода"] = st.number_input(
                        "Вода, м³", min_value=0.0, value=0.0, step=0.01,
                        key="owner_est_hot_water")
                    values["тепло"] = st.number_input(
                        "Тепло, Гкал", min_value=0.0, value=0.0, step=0.001,
                        format="%.3f", key="owner_est_hot_heat")
                else:
                    values["вода"] = st.number_input(
                        "Норматив воды, м³ на человека", min_value=0.0,
                        value=0.0, step=0.001, format="%.3f",
                        key="owner_est_hot_water_norm")
                    values["тепло"] = st.number_input(
                        "Норматив тепла, Гкал на человека", min_value=0.0,
                        value=0.0, step=0.0001, format="%.4f",
                        key="owner_est_hot_heat_norm")
            elif mode == "meter":
                values[""] = st.number_input(
                    "Объём, %s" % spec["unit"], min_value=0.0, value=0.0,
                    step=0.01, key="owner_est_volume_" + service)
            else:
                base = "м²" if spec["norm_per"] == "area" else "чел."
                values[""] = st.number_input(
                    "Норматив, %s / %s" % (spec["unit"], base), min_value=0.0,
                    value=0.0, step=0.001, format="%.3f",
                    key="owner_est_norm_" + service)
            selection["values"] = values
            selections.append(selection)
    if st.button("Рассчитать квитанцию", key="owner_est_calc"):
        if not selections:
            st.warning("Отметьте хотя бы одну услугу и выберите тариф.")
        else:
            st.session_state["owner_estimated_receipt"] = receipt_estimate.calculate_receipt(
                city, period, area, residents, selections, records=records,
                address=address)
    result = st.session_state.get("owner_estimated_receipt")
    if result:
        st.markdown("**Итог «как должно быть»: %s ₽**" % _rub(result.get("total")))
        st.caption("Город: %s · период: %s · адрес: %s · площадь: %s м² · "
                   "проживающих: %d." % (
                       result.get("city") or "—", result.get("period") or "—",
                       result.get("address") or "—", _rub(result.get("area")),
                       int(result.get("residents") or 0)))
        st.dataframe(pd.DataFrame(
            [receipt_estimate.row_columns(row) for row in result.get("rows") or []]),
            width="stretch", hide_index=True)
        st.caption("Содержание жилья и газ не считаются: их тарифов нет в официальном "
                   "реестре. Нормативы — из вашего ввода. Это черновик, а не "
                   "платёжный документ. Для сверки откройте вкладку «Две квитанции».")


def page_receipt_compare():
    """Две квитанции — 7.16: почтовая из «Документа» и расчётная из 7.15."""
    st.markdown("**Две квитанции на одном листе**")
    st.caption("Почтовая — активный документ из «Документа»; расчётная — последний "
               "расчёт из вкладки «Квитанция по адресу».")
    generated = st.session_state.get("owner_estimated_receipt")
    if not generated or not generated.get("rows"):
        st.info("Сначала рассчитайте квитанцию во вкладке «Квитанция по адресу».")
        return
    docs = st.session_state.get("doc_tray", [])
    active = doc_tray.active_doc(docs, st.session_state.get("doc_active"))
    if active is None:
        st.info("Почтовая квитанция не найдена. Загрузите её в раздел «Документ» "
                "и выберите активной.")
        return
    text_2 = str((active.get("result") or {}).get("text") or "")
    postal = receipt_advocate.analyze(text_2, field=receipt.parse_receipt(text_2))
    if not postal.get("rows"):
        st.info("В активном документе строки квитанции не найдены. Выберите "
                "почтовую квитанцию в разделе «Документ».")
        return
    result = receipt_compare.compare(postal["rows"], generated["rows"])
    left, right = st.columns(2)
    left.metric("Почтовая", "—" if result["postal_total"] is None
                else _rub(result["postal_total"]) + " ₽")
    right.metric("Расчётная", "—" if result["estimated_total"] is None
                 else _rub(result["estimated_total"]) + " ₽")
    st.caption("Итог по строкам: разница %s ₽ (%s)." % (
        _rub(result.get("total_difference")),
        result.get("total_status") or receipt_compare.CHECK))
    st.caption("Строк: %d · совпадает: %d · расхождение: %d · не проверено: %d." % (
        result["counts"]["rows"], result["counts"][receipt_compare.MATCH],
        result["counts"][receipt_compare.DIFF],
        result["counts"][receipt_compare.CHECK]))
    st.dataframe(pd.DataFrame(receipt_compare.table_rows(result)),
                 width="stretch", hide_index=True)
    st.caption("Объём, тариф и сумма сверяются по каждой услуге; для горячей воды — "
               "по компонентам «вода» и «тепло». «Не проверено» — данных не хватает, "
               "это не приговор. Числа считает код, не модель.")


def page_receipt_advocate():
    """Сверка квитанций: разбор из «Документа» → таблица-образец и категории."""
    st.markdown("**Сверка квитанций** — берёт разбор из раздела «Документ».")
    st.caption("Квитанция из «Документа» → строки, категории, объём × тариф и сумма.")
    if st.button("Сверка квитанций", key="owner_receipt_check"):
        st.session_state["owner_receipt_requested"] = True
        st.session_state["owner_manual_rows"] = []
        st.session_state.pop("owner_manual_doc", None)
    if not st.session_state.get("owner_receipt_requested"):
        st.info("Сначала разберите квитанцию в разделе «Документ», затем нажмите кнопку.")
        return

    docs = st.session_state.get("doc_tray", [])
    active = doc_tray.active_doc(docs, st.session_state.get("doc_active"))
    if active is None:
        st.info("Квитанция не найдена. Откройте «Документ», загрузите фото или PDF "
                "квитанции и вернитесь сюда.")
        return

    text_2 = str((active.get("result") or {}).get("text") or "")
    field_2 = receipt.parse_receipt(text_2)
    manual = st.session_state.setdefault("owner_manual_rows", [])
    if st.session_state.get("owner_manual_doc") != active.get("id"):
        manual.clear()
        st.session_state["owner_manual_doc"] = active.get("id")
    result_2 = receipt_advocate.analyze(text_2, field=field_2, manual_rows=manual)
    st.caption("Источник: раздел «Документ». Числа считает код, не модель.")
    st.markdown(receipt_advocate.render_html(result_2), unsafe_allow_html=True)

    with st.expander("Рукописная дописка (этап «а» — вручную)"):
        st.caption("В этапе «а» строку вписывает человек; она помечается «ручная строка». "
                   "Автопрочтение — следующий шаг 7.6.")
        manual_name_2 = st.text_input("Что написано от руки", key="owner_manual_name")
        manual_amount_2 = st.number_input("Сумма, ₽", min_value=0.0, step=0.01,
                                          format="%.2f", key="owner_manual_amount")
        if st.button("Добавить рукописную строку", key="owner_manual_add"):
            try:
                manual.append(receipt_advocate.manual_row(manual_name_2, manual_amount_2))
            except ValueError as problem:
                st.warning(str(problem))
            else:
                st.rerun()


def page_calc(short=False, prefix="calc"):
    """Расчёт за месяц: одна услуга по формуле закона + дополнительные услуги помещения."""
    st.markdown("### 1. Услуга по счётчику: P = V × T")
    st.caption("Формула из приложения № 2 к Правилам 354, раздел I, пункт 1: "
               "размер платы = объём × тариф.")
    left_2, right_2 = st.columns(2)
    volume = left_2.number_input("Объём по счётчику, м³", min_value=0.0, max_value=100000.0,
                               value=5.0, step=0.01, key=prefix + "_volume")
    tariff = right_2.number_input("Тариф, ₽ за м³", min_value=0.0, max_value=100000.0,
                                value=0.0, step=0.01, key=prefix + "_tariff")
    if tariff > 0:
        st.success("По формуле: %.2f м³ × %.2f ₽ = **%.2f ₽**" % (volume, tariff, volume * tariff))
    else:
        st.info("Тариф пока 0. Возьмите его из официальной таблицы региона — раздел "
                "**Тарифы и нормативы**. Придумывать тариф нельзя: это деньги.")
    st.markdown("### 2. Дополнительные услуги помещения — отдельный блок")
    st.caption("Это не коммунальные услуги: интернет, антенна, домофон, охрана, парковка. "
               "Коммунальные и дополнительные считаются отдельно и не смешиваются.")
    default_extra = pd.DataFrame([{"Наименование": "", "Сумма, ₽": 0.0, "Период": ""}])
    extra = st.data_editor(
        default_extra,
        num_rows="dynamic",
        width="stretch",
        key=prefix + "_extra",
        column_config={"Сумма, ₽": st.column_config.NumberColumn(format="%.2f")},
    )
    additional_total = rules_service.additional_total(
        extra.to_dict("records") if len(extra) else [])
    utilities = volume * tariff
    total = utilities + additional_total
    st.markdown("### 3. Итог")
    one, two, three = st.columns(3)
    one.metric("Коммунальные услуги", "%.2f ₽" % utilities)
    two.metric("Дополнительные услуги", "%.2f ₽" % additional_total)
    three.metric("Всего за месяц", "%.2f ₽" % total)
    st.dataframe([{"Коммунальные услуги, ₽": round(utilities, 2),
                   "Дополнительные услуги, ₽": round(additional_total, 2),
                   "Всего за месяц, ₽": round(total, 2)}],
                 width="stretch", hide_index=True)
    st.session_state["last_calculation"] = {
        "volume": round(volume, 2),
        "tariff": round(tariff, 2),
        "utilities_total": round(utilities, 2),
        "additional_total": round(additional_total, 2),
        "total": round(total, 2),
    }
    st.caption("Числа складывает код, а не модель: что ввели — то и посчитано. "
               "Коммунальные и дополнительные услуги идут отдельными столбцами.")
    if not short:
        st.caption("Адрес: карта сайта → «Расчёт за месяц».")
    st.caption("**Черновик. Требует проверки сотрудником.**")


@st.cache_data(show_spinner=False, max_entries=8)
def parse_receipt_ui(content, name_2):
    """Файл квитанции → поля и проверки. Временный файл после чтения удаляется.

    Личные данные не сохраняются программой: файл живёт только на время чтения.
    """
    import tempfile                           # noqa: PLC0415

    suffix_2 = ".pdf" if str(name_2).lower().endswith(".pdf") else ".jpg"
    with tempfile.TemporaryDirectory(prefix="neuro_receipt_", dir=settings.temp_dir()) as folder:
        temp_path = os.path.join(folder, "receipt" + suffix_2)
        try:
            with open(temp_path, "wb") as handle:
                handle.write(content)
            text_2, _angle = recognition.read_page_best(temp_path)
            if not text_2 or len(text_2.strip()) < 40:
                return None
            return receipt.parse_receipt(text_2)
        except Exception:      # noqa: BLE001 — файл не прочитался: покажем понятный отказ
            return None


def page_check():
    """Сверка квитанции: фото или файл → поля → арифметика → вывод."""
    st.subheader("Сверка квитанции")
    st.caption("Фото или файл квитанции → поля → проверка арифметики по каждой услуге. "
               "Личные данные показываются под маской: программа их читает, но не выставляет.")
    uploaded_2 = st.file_uploader("Квитанция: фото (jpg, png) или PDF",
                                   type=("jpg", "jpeg", "png", "pdf"))
    if not uploaded_2:
        st.info("Пока файла нет. Раньше квитанцию приходилось сверять глазами; теперь — "
                "подсчётом: объём × тариф против суммы в документе.")
        st.markdown("**Что будет считаться проверенным:**\n"
                    "* каждая услуга: объём × тариф = сумма в квитанции (± 2 копейки);\n"
                    "* сумма услуг = итог к оплате (± 2 копейки);\n"
                    "* расхождения покажем отдельной строкой — с ними и идти в заявление.")
        return
    with st.spinner("Читаю квитанцию…"):
        data = parse_receipt_ui(uploaded_2.getvalue(), uploaded_2.name)
    if data is None:
        st.error("Не удалось прочитать файл: фотография слишком тёмная, косая или мелкий "
                 "шрифт. Попробуйте снять ровно, при свете, целиком в кадре.")
        return
    field = data
    left_2, right_2 = st.columns(2)
    with left_2:
        st.markdown("**Сведения о документе**")
        for label, key_2 in (("Период", "period"), ("Площадь помещения, м²", "area_room"),
                              ("Проживающих", "residents"),
                              ("Площадь дома, м²", "area_house"),
                              ("Всего начислено, ₽", "charged_total"),
                              ("Итого к оплате, ₽", "payable_total"),
                              ("Задолженность, ₽", "debt"),
                              ("Последняя оплата, ₽", "last_payment")):
            value_2 = field.get(key_2)
            if value_2 is None:
                continue
            st.markdown("* %s: **%s**" % (label, value_2))
        if field.get("account"):
            st.markdown("* Лицевой счёт: **%s**" % receipt.mask(field["account"]))
        if field.get("address"):
            st.markdown("* Адрес: %s…" % str(field["address"])[:26])
    with right_2:
        st.markdown("**Услуги и проверка**")
        table_2 = receipt.services_table(field)
        if table_2:
            st.dataframe(table_2, width="stretch", hide_index=True)
        else:
            st.caption("Строки услуг не распознались — покажите документ в разделе «Документ».")
    checks_2 = field.get("checks") or {}
    st.divider()
    consistent = checks_2.get("total_consistent")
    if consistent is True:
        st.success("Арифметика квитанции сходится: сумма услуг %.2f ₽ равна итогу %.2f ₽ "
                   "(разница %.2f ₽). Строк услуг: %d, из них проверено по формуле: %d."
                   % (checks_2.get("services_total", 0), checks_2.get("document_total", 0),
                      checks_2.get("difference", 0),
                      checks_2.get("services_found", 0),
                      checks_2.get("services_consistent", 0)))
    elif consistent is False:
        st.warning("Расхождение: сумма услуг %.2f ₽ против итога %.2f ₽, разница **%.2f ₽**. "
                   "Это и есть повод для заявления — число уже посчитано."
                   % (checks_2.get("services_total", 0), checks_2.get("document_total", 0),
                      checks_2.get("difference", 0)))
    else:
        st.info("Итог к оплате в документе не распознался — проверка итога не выполнена. "
                "Проверены отдельные услуги: %d из %d."
                % (checks_2.get("services_consistent", 0),
                   checks_2.get("services_found", 0)))
    st.caption("Дальше: сверить эти числа с расчётом (раздел «Расчёт за месяц») и, если "
               "расхождение есть, открыть «Заявление».")
    st.caption("**Черновик. Требует проверки сотрудником.**")


def page_claim():
    """Заявление — вход в конструктор: шаблон, поля, сборка DOCX/PDF и журнал."""
    st.subheader("Заявление · конструктор документов")
    st.info("**Проект документа, подписывает человек.**")
    try:
        templates = docgen.load_templates()
    except docgen.DocgenError as problem:
        st.error(problem.user_text())
        return
    if not templates:
        st.error("Шаблоны документов не найдены. Проверьте data/templates.")
        return

    st.markdown("### Шаг 1. Шаблон")
    by_id = {item["id"]: item for item in templates}
    template_id = st.selectbox("Какой документ собираем", list(by_id),
                               format_func=lambda key: by_id[key]["title"],
                               key="docgen_template")
    document = st.session_state.get("last_document") or {}
    calculation = st.session_state.get("last_calculation") or {}
    if document:
        st.caption("Разобранный документ: %s · %s." % (document.get("name", ""),
                                                         document.get("type", "")))
    else:
        st.info("Разобранного документа пока нет. Откройте раздел «Документ» и разберите акт — "
                "поля подставятся сюда. Пока доступны только номер, дата и расчёт.")
    if calculation:
        st.caption("Последний расчёт: коммунальные %.2f ₽, дополнительные %.2f ₽, всего %.2f ₽."
                   % (float(calculation.get("utilities_total", 0)),
                      float(calculation.get("additional_total", 0)),
                      float(calculation.get("total", 0))))
    else:
        st.caption("Расчёта пока нет: откройте «Расчёт за месяц», и суммы подставятся сюда.")

    try:
        view = docgen.preview(template_id, document.get("fields", []), calculation)
    except docgen.DocgenError as problem:
        st.error(problem.user_text())
        return

    st.markdown("### Шаг 2. Поля документа")
    rows = [{"Поле": item["label"], "Значение": item["value"] or "—",
             "Статус": "заполнено" if item["filled"] else "не заполнено",
             "Откуда": item["source"]} for item in view["fields"]]

    def mark_missing(row):
        colour = "background-color: #ffe5e5" if row["Статус"] == "не заполнено" else ""
        return [colour] * len(row)

    st.dataframe(pd.DataFrame(rows).style.apply(mark_missing, axis=1),
                 width="stretch", hide_index=True)
    if view["missing"]:
        st.warning("Не заполнено: %s. Поля подсвечены; их подписывает или дополняет сотрудник."
                   % ", ".join(view["missing"]))
    st.caption("Номер и дата будут присвоены при сборке: %s от %s." % (view["number"], view["date"]))

    st.markdown("### Шаг 3. Сборка и выгрузка")
    if st.button("Собрать документ", key="docgen_generate"):
        try:
            result = docgen.generate(template_id, document.get("fields", []), calculation)
        except docgen.DocgenError as problem:
            st.error(problem.user_text())
        else:
            st.session_state["docgen_result"] = result

    result = st.session_state.get("docgen_result")
    if result and result["template"]["id"] == template_id:
        st.success("Документ собран: %s № %s от %s."
                   % (result["template"]["title"], result["number"], result["date"]))
        st.caption("**Черновик. Требует проверки сотрудником.**")
        left_2, right_2 = st.columns(2)
        left_2.download_button("Скачать DOCX", result["docx_bytes"],
                               file_name=result["docx_name"],
                               mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document")
        right_2.download_button("Скачать PDF", result["pdf_bytes"],
                                file_name=result["pdf_name"], mime="application/pdf")
        with st.expander("Журнал: что записано"):
            st.json(result["journal"])


def page_uk():
    """Управляющая компания: начисления, квитанции, обращения."""
    st.subheader("Управляющая компания")
    st.caption("Тот же движок, обратный ход: посчитать, напечатать, разобрать обращение.")
    tabs_2 = st.tabs(["Начисления", "Квитанции и бланки", "Обращения"])
    with tabs_2[0]:
        st.markdown("**Начисления** — расчёт по формулам ПП 354 и тарифам региона.")
        page_calc(short=True, prefix="uk")
    with tabs_2[1]:
        st.markdown("**Квитанции и бланки** — листы A4 из приложений законов: журналы, акты, "
                    "паспорта готовности, формы электронного паспорта дома.")
        st.markdown("Скачивание по одному бланку: **Законы** → документ → "
                    "**Бланки и таблицы приложений**.")
        if st.button("Открыть законы и бланки"):
            go_to_page("laws")
    with tabs_2[2]:
        st.markdown("**Обращения жителей** — фото заявления или акта → поля → карточка "
                    "документа и срок ответа.")
        st.caption("Распознавание уже работает в разделе «Документ».")
        if st.button("Открыть раздел «Документ»"):
            go_to_page("doc")
    with st.expander("План развития"):
        st.markdown("* печать квитанции по расчёту;\n"
                    "* сверка «начислено против оплачено»;\n"
                    "* журнал обращений со сроками ответа;")


OFFICIAL = (
    ("ГИС ЖКХ — тарифы и нормативы по вашему региону",
     "https://dom.gosuslugi.ru/", "государственная система ЖКХ, раздел тарифов"),
    ("ФАС России — тарифное регулирование",
     "https://fas.gov.ru/", "федеральная служба по тарифам: решения и разъяснения"),
    ("Официальное опубликование правовых актов",
     "http://publication.pravo.gov.ru/", "первоисточник: акты региона о тарифах и нормативах"),
    ("Правительство России — документы",
     "http://government.ru/docs/", "постановления Правительства, включая ПП 354, 491, 290"),
    ("Единая информационно-аналитическая система ФАС",
     "https://eias.fas.gov.ru/", "реестр установленных тарифов"),
)


def page_tariffs():
    """Тарифы и нормативы: только официальные источники, со ссылками и датой."""
    st.subheader("Тарифы и нормативы — только официальные источники")
    st.markdown("**Правило дома:** числа берутся из официальной публикации, с датой вступления "
                "в силу и ссылкой на первоисточник. Чужие сайты и перепечатки не годятся: "
                "это деньги, и проверять их надо по первоисточнику.")
    st.markdown("**Официальные адреса** (открываются в браузере):")
    for title_name, address, hint in OFFICIAL:
        st.markdown("* [%s](%s) — %s" % (title_name, address, hint))
    st.divider()
    tariff_records = receipt_advocate.load_tariff_registry()
    regions = sorted({str(item.get("region") or "") for item in tariff_records})
    region_text = ", ".join(regions) if regions else "нет"
    tariff_state = ("**есть** — %d записей: %s" % (len(tariff_records), region_text)
                    if tariff_records else
                    "**нет** — официального реестра тарифов в data/ нет")
    st.markdown("**Что вписано в программу сейчас:**")
    st.markdown("| Что | Состояние |\n|---|---|\n"
                "| Формулы расчёта (приложение № 2 ПП 354) | **есть** — 8 разделов, 24 формулы |\n"
                "| Перерасчёт за некачественную услугу (приложение № 1) | **есть** — пункты 14 и 15 |\n"
                "| Тарифы и нормативы региона | %s |\n"
                "| Льготы и компенсации | **нет** — нужен перечень региона |" % tariff_state)
    if tariff_records:
        st.success("Тарифы сверяются по официальному реестру. Не подтверждённый тариф "
                   "остаётся «тариф не проверен», а не «не совпал».")
        rows_2 = [{
            "Регион": item.get("region", ""),
            "Услуга": item.get("service", ""),
            "Единица": item.get("unit", ""),
            "Значение": item.get("value"),
            "Поставщик": item.get("provider", ""),
            "С 1": item.get("effective_from", ""),
            "По": item.get("effective_to", ""),
            "Акт и дата": item.get("source_date", ""),
            "Проверен": item.get("checked_at", ""),
            "Источник": item.get("source_url", ""),
        } for item in tariff_records]
        with st.expander("Показать реестр тарифов (%d записей)" % len(tariff_records)):
            st.dataframe(pd.DataFrame(rows_2), hide_index=True, width="stretch")
        st.caption("В реестре — только официальные публикации; у каждой записи есть ссылка "
                   "и дата проверки. Горячая вода в Туле и Москве — двухкомпонентная; "
                   "тарифы на отопление и горячую воду зависят от поставщика.")
    else:
        st.info("Назовите город или регион — подберу официальные акты о тарифах и нормативах "
                "и впишу их в программу со ссылками и датами.")


def tree_markup(size="tall", title="Схема сайта", big=False):
    """Схема сайта блоками сверху вниз: главная → ветви → их ветви.

    Зачем защита: 30.11.2026 сайт упал с AttributeError — на сервере в памяти осталась
    старая версия `sitemap.py` без нужной функции, а новый `app.py` её уже звал. Теперь
    отсутствие функции не роняет страницу: покажем кнопки и честную подпись.
    """
    for function_name in ("chart_vertical", "chart_html", "tree_html"):
        build = getattr(sitemap, function_name, None)
        if not callable(build):
            continue
        attempts = ((dict(size=size, title=title, big=big), dict(size=size, title=title), dict(),
                    None) if function_name == "chart_html"
                   else (dict(size=size, title=title), dict(), None))
        for args in attempts:
            try:
                return build(**args) if args is not None else build()
            except TypeError:
                continue
            except Exception:      # noqa: BLE001
                return ""
    return ""


def show_tree(size_2="tall", fallback_prefix="дерево", columns_2=1, big=False):
    """Показать схему сайта; если её нет — кнопки. True, если схема показана."""
    markup_2 = tree_markup(size=size_2, big=big)
    if markup_2:
        st.markdown(markup_2, unsafe_allow_html=True)
        return True
    st.caption("Схема недоступна (модуль карты на сервере старой версии) — "
               "вот те же страницы кнопками.")
    map_buttons(columns=columns_2, prefix=fallback_prefix)
    return False


def map_buttons(columns=4, prefix="map"):
    """Карта сайта кнопками: работает без рамок и переходов внутри HTML.

    Квадратики-ссылки в HTML не сработали на сайте (рамка запрещает переход),
    поэтому переходы сделаны родными кнопками Streamlit. Каждая подписана номером страницы.
    """
    cols = st.columns(columns)
    for place, (key_2, number_2, title_name, hint, audience) in enumerate(sitemap.PAGES):
        with cols[place % columns]:
            label = "%d · %s" % (number_2, title_name)
            if audience == "ук":
                label = "%d · %s (УК)" % (number_2, title_name)
            elif audience == "собственник":
                label = "%d · %s (С)" % (number_2, title_name)
            if st.button(label, key="%s_%s" % (prefix, key_2), width="stretch",
                         help=hint):
                go_to_page(key_2)


def show_scheme():
    """Графическая схема работы приложения — под картой сайта."""
    try:
        import scheme      # noqa: PLC0415
        st.markdown("### Как работает приложение")
        st.caption("Блоки и связи: что куда передаётся, что делает код и где "
                   "помогает локальная модель.")
        st.markdown(scheme.scheme_html(), unsafe_allow_html=True)
        cols_2 = st.columns(2)
        with cols_2[0]:
            st.link_button("Открыть схему работы страницей (HTML)",
                           "/app/static/schemes/scheme.html")
        poster = os.path.join(app_root(), "docs", "scheme", "scheme-A1.pdf")
        if os.path.exists(poster):
            with cols_2[1]:
                with open(poster, "rb") as handle:
                    st.download_button("Скачать схему на лист A1 (PDF)",
                                       handle.read(),
                                       file_name="схема-работы-приложения-A1.pdf",
                                       mime="application/pdf", key="scheme_a1_pdf")
    except Exception:      # noqa: BLE001 — модуля схемы может не быть
        pass


def show_extra_schemes():
    """Два листа-схемы в конце карты сайта: оркестрация и внутри продукта."""
    items = [
        ("orchestration-scheme.html", "Лист 1 — оркестрация (HTML)"),
        ("product-scheme.html", "Лист 2 — внутри продукта (HTML)"),
    ]
    schemes_dir = os.path.join(app_root(), "static", "schemes")
    have = []
    for name, label in items:
        if os.path.exists(os.path.join(schemes_dir, name)):
            have.append((name, label))
    if not have:
        return
    st.markdown("### Схемы работы: два листа")
    st.caption("Нажмите кнопку — схема откроется отдельной страницей в браузере "
               "(не скачивается). Лист 1 — оркестрация, лист 2 — внутри продукта.")
    cols_2 = st.columns(len(have))
    for place, (name, label) in enumerate(have):
        with cols_2[place]:
            st.link_button(label, "/app/static/schemes/" + name)


def page_map():
    """Карта сайта: большая горизонтальная карта в нижней части страницы."""
    st.subheader("Карта сайта — 14 страниц")
    st.caption("Нажмите любой блок — нужная страница откроется. Номер — номер страницы.")
    build = getattr(sitemap, "wide_map", None)
    if callable(build):
        try:
            st.markdown(build(), unsafe_allow_html=True)
            show_scheme()
            show_extra_schemes()
            return
        except Exception:      # noqa: BLE001 — модуль карты старой версии
            pass
    # Запасной путь для старого модуля карты: дерево и кнопки.
    if not show_tree(size_2="tall", fallback_prefix="map_page", columns_2=4, big=True):
        st.markdown("**Карта недоступна — те же страницы кнопками**")
        show_scheme()
        show_extra_schemes()
        return
    st.markdown("**Если ссылки не открываются — те же страницы кнопками**")
    map_buttons(columns=4, prefix="map_page_k")
    show_scheme()
    show_extra_schemes()


def metal_background():
    """Серо-металлический фон из очень мелких треугольников (файл фон_металл.png)."""
    path_2 = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                        "фон_металл.png")
    if not os.path.exists(path_2):
        return
    with open(path_2, "rb") as f:
        data = base64.b64encode(f.read()).decode("ascii")
    st.html(
        "<style>"
        ".stApp, [data-testid='stApp'], [data-testid='stAppViewContainer'] {"
        "  background-image: url('data:image/png;base64," + data + "');"
        "  background-size: 240px 240px;"
        "  background-repeat: repeat;"
        "}"
        "header[data-testid='stHeader'] { background: transparent !important; }"
        "</style>"
    )


def brand_title():
    """Заголовок титула: оригинальное «ВеДОМости» с титульного листа."""
    logo = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                        "design", "logo-dom.png")
    if os.path.exists(logo):
        with open(logo, "rb") as handle:
            encoded = base64.b64encode(handle.read()).decode("ascii")
        st.markdown(
            '<div class="brand-title"><span class="lit">Ве</span>'
            '<img class="dom-img" alt="ДОМ" src="data:image/png;base64,%s">'
            '<span class="lit">ости</span></div>' % encoded,
            unsafe_allow_html=True)
        return
    st.markdown('<div class="brand-title">ВеДОМости</div>', unsafe_allow_html=True)


def brand_plaque():
    """Плашка «Нейросотрудникѣ» с заставки — на всех страницах, чуть меньше."""
    st.markdown('<div class="brand-sub">Нейросотрудникѣ</div>', unsafe_allow_html=True)


def brand_splash():
    """Титульный лист — наша заставка из design/ (один файл, всё внутри).

    Если файла нет — возвращаем False, и главная собирается по-старому.
    """
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                        "design", "титул-заставка-2.html")
    if not os.path.exists(path):
        return False
    import streamlit.components.v1 as components      # noqa: PLC0415

    with open(path, encoding="utf-8") as handle:
        markup = handle.read()
    components.html(markup, height=1000, scrolling=False)
    return True


def presentation_viewer():
    """Три презентации под заставкой: каждая открывается в новой вкладке."""
    st.subheader("Презентации")
    items = (
        ("Выбрать презентацию 1", "/app/static/presentation/viewer-defense.html",
         "Официальная защита — 20 слайдов; голос женский или мужской."),
        ("Выбрать презентацию 2", "/app/static/presentation/viewer-instruction.html",
         "Визуальная инструкция — 17 слайдов, 14 экранов приложения."),
        ("Выбрать презентацию 3", "/app/static/presentation/viewer-mixed.html",
         "Смешанная — 20 слайдов: официальная часть и экраны инструкции."),
    )
    columns = st.columns(3)
    for column, (label, url, caption) in zip(columns, items):
        with column:
            st.link_button(label, url)
            st.caption(caption)
    st.caption("Каждая презентация открывается в новой вкладке; "
               "закройте её крестиком и выберите другую.")


def brand_font():
    """Наши шрифты в приложении: «Ведомости» — первый, «Нейросотрудникѣ» — контуром."""
    folder_2 = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    files = {
        "NSRegular": os.path.join(folder_2, "Нейросотрудник-Ять.ttf"),
        "NSContour": os.path.join(folder_2, "Нейросотрудник-Контур-Ять.ttf"),
    }
    pieces = []
    for name_2, path_2 in files.items():
        if not os.path.exists(path_2):
            continue
        with open(path_2, "rb") as f:
            data = base64.b64encode(f.read()).decode("ascii")
        pieces.append(
            "@font-face { font-family: '%s'; "
            "src: url('data:font/ttf;base64,%s') format('truetype'); }" % (name_2, data)
        )
    if not pieces:
        return
    pieces.append(
        "h1, [data-testid='stHeading'] h1 {"
        "  font-family: 'NSRegular' !important;"
        "  font-size: 160px !important;"
        "  line-height: 1.0 !important;"
        "  color: #7a7f86 !important;"
        "}"
        ".brand-title {"
        "  font-family: 'NSRegular';"
        "  font-size: 160px;"
        "  line-height: 0.95;"
        "  height: 185px;"
        "  color: #4A4F55;"
        "  margin: 0 0 4px 0;"
        "}"
        ".brand-sub {"
        "  display: inline-flex;"
        "  align-items: center;"
        "  background: #FFFFFF;"
        "  border: 2px solid rgba(31,78,95,.6);"
        "  border-radius: 13px;"
        "  box-shadow: 0 4px 10px rgba(0,0,0,.6);"
        "  padding: 4px 18px 6px;"
        "  margin: 6px 0 0 0;"
        "  font-family: 'NSContour';"
        "  font-size: clamp(24px, 1.9vw, 32px);"
        "  line-height: 1.05;"
        "  letter-spacing: 0.06em;"
        "  color: #1F4E5F;"
        "  white-space: nowrap;"
        "}"
        ".brand-info {"
        "  font-size: 14px;"
        "  line-height: 1.5;"
        "  color: #5b6672;"
        "  vertical-align: middle;"
        "}"
        ".brand-line { margin: 0 0 6px 0; }"
        ".st-key-brand_row {"
        "  display: grid !important;"
        "  grid-auto-flow: column;"
        "  grid-auto-columns: 1fr;"
        "  gap: 10px !important;"
        "  align-items: stretch !important;"
        "  width: max-content !important;"
        "  margin: 6px 0 0 0 !important;"
        "  padding: 0 !important;"
        "}"
        ".st-key-brand_row > div {"
        "  width: 100% !important;"
        "}"
        ".st-key-brand_row .brand-sub {"
        "  width: 100% !important;"
        "  margin: 0 !important;"
        "  box-sizing: border-box;"
        "  justify-content: center;"
        "}"
        ".st-key-brand_row .stButton {"
        "  width: 100% !important;"
        "  height: 100% !important;"
        "}"
        # Кнопка «← Карта сайта»: зелёная, рамка 2px, тень, курсив, белым по зелёному.
        ".st-key-brand_row button {"
        "  width: 100% !important;"
        "  height: calc(clamp(24px, 1.9vw, 32px) * 1.05 + 14px) !important;"
        "  min-height: 0 !important;"
        "  padding: 0 10px !important;"
        "  background: #2E9E4F !important;"
        "  color: #FFFFFF !important;"
        "  border: 2px solid #000000 !important;"
        "  border-radius: 8px !important;"
        "  box-shadow: 0 4px 10px rgba(0,0,0,.35) !important;"
        "  font-family: 'PT Serif', Georgia, serif !important;"
        "  font-style: italic !important;"
        "  font-weight: 700 !important;"
        "  font-size: 16px !important;"
        "  letter-spacing: 0.03em !important;"
        "}"
        ".st-key-brand_row button:hover {"
        "  background: #268A43 !important;"
        "  color: #FFFFFF !important;"
        "  border-color: #000000 !important;"
        "}"
        ".st-key-brand_row button p {"
        "  font-family: 'PT Serif', Georgia, serif !important;"
        "  font-style: italic !important;"
        "  font-weight: 700 !important;"
        "  font-size: 16px !important;"
        "  color: #FFFFFF !important;"
        "}"
        ".block-container, [data-testid='stMainBlockContainer'] {"
        "  padding-top: 0.5rem !important;"
        "}"
        "h1 { margin-top: 0 !important; }"
    )
    pieces.append(r'''
.brand-title .lit {
  filter: drop-shadow(0 3px 3px rgba(0,0,0,.7));
  background-image: url("data:image/svg+xml;base64,PHN2ZyB4bWxucz0naHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmcnIHdpZHRoPSc4OCcgaGVpZ2h0PSc1Nic+PGRlZnM+PGZpbHRlciBpZD0nZycgeD0nLTYwJScgeT0nLTYwJScgd2lkdGg9JzIyMCUnIGhlaWdodD0nMjIwJSc+PGZlR2F1c3NpYW5CbHVyIHN0ZERldmlhdGlvbj0nMS40Jy8+PC9maWx0ZXI+PC9kZWZzPjxnIGZpbGw9JyNmZmZmZmYnPjxyZWN0IHg9JzQnIHk9JzQnIHdpZHRoPScxMicgaGVpZ2h0PScxOScgcng9JzEnLz48cmVjdCB4PSc2NCcgeT0nNCcgd2lkdGg9JzEyJyBoZWlnaHQ9JzE5JyByeD0nMScvPjxyZWN0IHg9JzM0JyB5PSczNCcgd2lkdGg9JzEyJyBoZWlnaHQ9JzE5JyByeD0nMScvPjxyZWN0IHg9JzY0JyB5PSczNCcgd2lkdGg9JzEyJyBoZWlnaHQ9JzE5JyByeD0nMScvPjwvZz48ZyBmaWxsPScjYmRhNzVlJyBvcGFjaXR5PScuOCc+PHJlY3QgeD0nNScgeT0nNScgd2lkdGg9JzEwJyBoZWlnaHQ9JzE3JyByeD0nMScvPjxyZWN0IHg9JzY1JyB5PSc1JyB3aWR0aD0nMTAnIGhlaWdodD0nMTcnIHJ4PScxJy8+PHJlY3QgeD0nMzUnIHk9JzM1JyB3aWR0aD0nMTAnIGhlaWdodD0nMTcnIHJ4PScxJy8+PHJlY3QgeD0nNjUnIHk9JzM1JyB3aWR0aD0nMTAnIGhlaWdodD0nMTcnIHJ4PScxJy8+PC9nPjwvc3ZnPg=="), linear-gradient(#4A4F55, #4A4F55);
  background-size: 0.367em 0.233em, 100% 100%;
  background-repeat: repeat, no-repeat;
  -webkit-background-clip: text;
  background-clip: text;
  color: transparent;
  -webkit-text-fill-color: transparent;
  -webkit-text-stroke: 1px rgba(255,255,255,.9);
}
.brand-title .dom-img {
  height: 0.583em;
  vertical-align: -0.038em;
  margin: 0 0.012em;
  filter: drop-shadow(0 3px 3px rgba(0,0,0,.7));
}
''')
    st.html("<style>" + "".join(pieces) + "</style>")


def main():
    metal_background()
    brand_font()
    # Если в адресе стоит ?page=…, показываем нужный раздел карты сайта.
    page_2 = current_page()
    if page_2 and page_2 != "home":
        pages_2 = {"map": page_map, "owner": page_owner, "calc": page_calc,
                    "check": page_check, "claim": page_claim, "uk": page_uk,
                    "tariffs": page_tariffs,
                    "doc": tab_document, "laws": tab_laws,
                    "law": tab_laws, "blanks": tab_laws,
                    "glossary": tab_glossary, "about": tab_about}
        render = pages_2.get(page_2)
        if render is not None:
            brand_title()
            # Плашка и кнопка возврата — в один ряд, одинаковые, зазор 10px.
            with st.container(key="brand_row"):
                brand_plaque()
                if st.button("← Карта сайта", key="back_map_btn"):
                    go_to_page("home")
            st.divider()
            render()
            return

    # Если в адресе стоит ?law=…, показываем сразу страницу этого закона:
    # клик по карточке не должен сначала выбрасывать в «Нейросотрудникѣ».
    if current_law():
        records = core.load_base()
        item = next((entry for entry in laws.catalog(records)
                     if entry["file"] == current_law()), None)
        if item is not None:
            brand_title()
            brand_plaque()
            if st.button("← Ко всем законам · к вопросам по закону"):
                close_law()
            laws_document(records)
            return

    # Слева — заголовок и разделы, справа — дерево сайта (просьба пользователя: справа на главной,
    # примерно 500 × 800 точек, отдельно от левой части).
    if brand_splash():
        # Ссылки заставки живут в iframe (components.html): в песочнице переходы
        # «наверх» заблокированы. Ловим её сообщение postMessage и переходим
        # в этой же вкладке (страницы не плодятся, кнопка «назад» возвращает на заставку).
        st.html(
            "<script>"
            "window.addEventListener('message', function (e) {"
            "  if (e.data && e.data.type === 'neuro-nav' && typeof e.data.url === 'string') {"
            "    window.location.href = e.data.url;"
            "  }"
            "});"
            "</script>",
            unsafe_allow_javascript=True,
        )
        presentation_viewer()
        return

    pack = schema.load_schema()
    left_col, right_col = st.columns([2.3, 1], gap="medium")
    with left_col:
        brand_title()
        brand_plaque()
        st.markdown(
            '<div class="brand-line">'
            '<span class="brand-info">Документация (ЖКХ), законы, тарифы, сверка счетов — '
            'в одном приложении. Локально: движок Ollama и распознавание работают на этом '
            'компьютере. Набор данных: %s · сектор: %s · версия набора %s · ядро версии %s. '
            'Сборка: %s · модуль карты версии %s</span>'
            '</div>'
            % (pack.get("pack_name", ""), pack.get("sector", ""),
               pack.get("pack_version", 0), (pack.get("core") or {}).get("core_version", 0),
               BUILD, sitemap.VERSION),
            unsafe_allow_html=True)
    with right_col:
        if show_tree(size_2="tall", fallback_prefix="главная", columns_2=1):
            st.caption("Раскройте узел и нажмите страницу — она откроется. "
                       "Если ссылка не сработает, ниже кнопки.")


logging_utils.configure_logging()
main()









