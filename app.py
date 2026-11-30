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
import importlib
import os
import platform
import sys
import tempfile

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
import schema              # noqa: E402
import sitemap             # noqa: E402
import title_page            # noqa: E402
import recognition         # noqa: E402

st.set_page_config(page_title="Нейро-сотрудник", page_icon="🏢", layout="wide")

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
    """Есть ли локальный движок Ollama (на облаке его нет — это нормально)."""
    try:
        import urllib.request
        request = urllib.request.Request(core.ENGINE_URL + "/api/tags", method="GET")
        with urllib.request.urlopen(request, timeout=3) as response:
            return response.status == 200
    except Exception:      # noqa: BLE001
        return False


def analyse_text(pages, name):
    """Разбор готового текста: вид, поля, коды, карточка, значимость."""
    full_text = "\n".join(page["text"] for page in pages)
    doc_type = core.document_type(full_text)
    fields = core.extract_fields(pages, doc_type)
    if len(fields) < 6:          # догадки — только когда правилами нашлось мало
        fields += core.guess_fields(pages, fields, limit=6)
    fields = core.mark_values(fields)
    card = core.document_card(doc_type, fields, [])
    blank = core.empty_form(full_text, fields)
    checks = codes.check_text(full_text)
    abbreviations = glossary.find_in_text(full_text)
    return {"pages": pages, "text": full_text, "type": doc_type, "fields": fields,
            "card": card, "blank": blank, "checks": checks,
            "abbreviations": abbreviations, "name": name, "codes": []}


def read_document(uploaded):
    """Прочитать загруженный файл: (pages, document_name, needs_ocr, temp_path).

    pages = [{"page": 1, "text": "…"}] — так же, как в остальных модулях.
    """
    suffix = os.path.splitext(uploaded.name)[1].lower()
    handle, path = tempfile.mkstemp(suffix=suffix)
    with os.fdopen(handle, "wb") as file_handle:
        file_handle.write(uploaded.getvalue())

    pages, needs_ocr = [], False
    if suffix == ".pdf":
        try:
            import pymupdf
            document = pymupdf.open(path)
            try:
                for number, sheet in enumerate(document, 1):
                    text = (sheet.get_text() or "").strip()
                    pages.append({"page": number, "text": text})
            finally:
                document.close()
            needs_ocr = sum(len(page["text"]) for page in pages) < 40
        except Exception:      # noqa: BLE001
            pages, needs_ocr = [], True
    else:
        pages, needs_ocr = [], True

    if needs_ocr:
        text, _ = recognition.read_page_best(path, 1)
        pages = [{"page": 1, "text": text}]
        needs_ocr = not text.strip()
    return pages, uploaded.name, needs_ocr, path


def _png_on_disk(payload):
    """Сохранить байты картинки во временный файл — нужен для определения поворота."""
    handle, path = tempfile.mkstemp(suffix=".png")
    with os.fdopen(handle, "wb") as file_handle:
        file_handle.write(payload)
    return path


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
            angle = recognition.orientation_angle(_png_on_disk(blob))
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
    """Собрать страницу просмотра с инструментами (картинка уже внутри, как data URL)."""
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
 .holder { padding:12px; display:flex; justify-content:center; }
 img.doc { display:block; background:#fff; transform-origin:top left; transition:transform .12s; }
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
  <img class="doc" id="doc" src="__SRC__" alt="оригинал документа">
</div>
<script>
let zoomLevel = 1, angle = 0, inverted = false;
const doc = document.getElementById('doc');
const info = document.getElementById('info');
const holder = document.getElementById('holder');
function update() {
  doc.style.transform = 'rotate(' + angle + 'deg) scale(' + zoomLevel + ')';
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
update();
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


def zoom_crop(image, scale, shift_x, shift_y):
    """Вырезать область и растянуть её — так работает приближение.

    scale    — во сколько раз приближаем (1 = весь sheet);
    shift_x  — сдвиг по ширине 0…1 (0 — левый край, 1 — правый);
    shift_y  — сдвиг по высоте 0…1 (0 — верх, 1 — низ).
    """
    import cv2
    if scale <= 1.01:
        return image
    height, width = image.shape[:2]
    window_w, window_h = max(64, int(width / scale)), max(64, int(height / scale))
    left = int((width - window_w) * min(max(shift_x, 0.0), 1.0))
    top = int((height - window_h) * min(max(shift_y, 0.0), 1.0))
    crop = image[top:top + window_h, left:left + window_w]
    return cv2.resize(crop, (width, height), interpolation=cv2.INTER_CUBIC)


def badge(kind):
    """Метка значимости цветом (рамку рисуем вокруг значения в таблице)."""
    if not kind:
        return ""
    entry = core.SENSITIVITY.get(kind, {})
    return (":%s[**%s**]" % ("red" if kind == "секрет" else "violet", entry.get("label", "")))


# --------------------------------------------------------------------------------- вкладки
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

    source = st.radio("Откуда берём документ",
                      options=["Файл", "Вставить текст", "Показать пример"],
                      horizontal=True)

    pages, name, needs_ocr, path = [], "", False, None
    if source == "Файл":
        uploaded = st.file_uploader("Загрузите PDF или фото документа (JPG, PNG)",
                                    type=["pdf", "jpg", "jpeg", "png", "tif", "tiff", "webp"])
        if not uploaded:
            st.caption("PDF с текстовым слоем читается в любом случае. Фото — только при "
                       "локальном запуске, где установлен Тесеракт.")
            return
        with st.spinner("Читаю документ…"):
            pages, name, needs_ocr, path = read_document(uploaded)
    elif source == "Вставить текст":
        pasted = st.text_area("Текст документа", height=220,
                              placeholder="Вставьте сюда текст заявления, акта или чека")
        if not pasted.strip():
            st.caption("Пока пусто. Вставьте текст — и приложение разберёт его так же, как файл.")
            return
        pages, name = [{"page": 1, "text": pasted}], "текст, вставленный вручную"
    else:
        st.caption("Это встроенный пример акта проверки вентиляционных каналов — чтобы увидеть, "
                   "как работает разбор, без подготовки файла.")
        pages, name = [{"page": 1, "text": DEMO_DOCUMENT}], "пример: акт проверки вентканалов"

    if not any(page["text"].strip() for page in pages):
        st.error(
            "**Текст не прочитан.** Причин две: в файле нет текстового слоя (это скан или фото) "
            "и на этом сервере нет программы распознавания.\n\n"
            "Что делать: 1) загрузите PDF с текстом; 2) вставьте текст вручную; "
            "3) запустите приложение на своём компьютере — там фото читается."
        )
        image = document_image(path) if path else None
        if image is not None:
            st.image(image, caption="Загруженный снимок: сверьте глазами", use_container_width=True)
        return

    with st.spinner("Разбираю документ…"):
        result = analyse_text(pages, name)
        if path:
            found = codes.find_codes(path)
            extra = codes.parse_codes(found)
            if extra:
                result["fields"] = core.mark_values(result["fields"] + extra)
                result["codes"] = found
                result["card"] = core.document_card(result["type"], result["fields"], found)
        if needs_ocr:
            st.warning("В файле нет текстового слоя — читал распознаванием, качество зависит "
                       "от снимка.")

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
            st.dataframe(table, use_container_width=True, hide_index=True)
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
                         use_container_width=True, hide_index=True)

        if result["abbreviations"]:
            st.markdown("### Сокращения в документе")
            for key in result["abbreviations"]:
                st.markdown("- **%s** — %s" % (key, glossary.tooltip(key)))

        with st.expander("Что прочитано с документа (%d знаков, %d цифр)"
                         % (len(result["text"]),
                            sum(1 for symbol in result["text"] if symbol.isdigit()))):
            st.code(result["text"][:4000] or "текст не распознан")

        act = core.build_act_text(fields, name, masks)
        st.download_button("Скачать черновик акта (TXT)", act,
                           file_name="act.txt", mime="text/plain")

    with right:
        st.markdown("### Оригинал документа")
        image = document_image(path) if path else None
        if image is None:
            st.info("Показан текст без картинки: для вставленного текста и примера "
                    "оригинала нет.")
        else:
            loupe_viewer(image, height=760)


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


def law_page_total(file_name):
    """Сколько листов в законе (0 — официальный текст, листается прокруткой)."""
    entry = laws.entry_by_file(file_name)
    return laws.page_count(entry) if entry else 0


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


LAW_TEXT_TEMPLATE = """<!DOCTYPE html><html lang="ru"><head><meta charset="utf-8">
<title>__LABEL__</title>
<style>
 html, body { height:100%; margin:0; font-family:"PT Serif","Times New Roman",Georgia,serif;
               background:#eef1f5; color:#141a22; }
 .bar { position:sticky; top:0; display:flex; gap:8px; align-items:center; padding:8px 12px;
        background:#1f2b3a; color:#fff; font-family:"Segoe UI",Arial,sans-serif; z-index:5; }
 .bar button { padding:6px 12px; border-radius:6px; border:1px solid #6b7a8c; background:#3b4552;
               color:#fff; font-size:14px; font-weight:600; cursor:pointer; }
 .bar button:hover { background:#48545f; }
 .bar .name { font-size:13px; font-weight:700; margin-left:auto; }
 .sheet { max-width:900px; margin:16px auto 40px; background:#fff; padding:40px 48px;
          box-shadow:0 6px 20px rgba(20,30,50,.12); font-size:16px; line-height:1.5; }
 .sheet h1 { font-size:22px; margin:0 0 6px; }
 .sheet .sub { font-family:"Segoe UI",Arial,sans-serif; font-size:13px; color:#6b7785;
               margin-bottom:22px; }
 .sheet p { margin:0 0 6px; text-align:justify; white-space:pre-wrap; }
</style></head><body>
<div class="bar">
  <button onclick="stepFont(-1)">−</button>
  <button onclick="stepFont(1)">+</button>
  <button onclick="resetFont()">обычный шрифт</button>
  <span class="name">__SHORT__ · строк: __LINES__</span>
</div>
<div class="sheet" id="sheet">
  <h1>__LABEL__</h1>
  <div class="sub">официальный текст из базы знаний программы · файл __FILE__</div>
  __BODY__
</div>
<script>
const BASE = 16;
const sheet = document.getElementById('sheet');
let current = BASE;
function apply() {
  sheet.style.fontSize = current + 'px';
  sheet.querySelector('h1').style.fontSize = Math.round(current * 1.4) + 'px';
}
function stepFont(delta) { current = Math.min(28, Math.max(12, current + delta)); apply(); }
function resetFont() { current = BASE; apply(); }
apply();
</script></body></html>"""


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
  <div class="footer">Титульный лист собран программой «Нейро-сотрудник» по официальному тексту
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


LAW_TEXT_TEMPLATE = """<!DOCTYPE html><html lang="ru"><head><meta charset="utf-8">
<title>__LABEL__</title>
<style>
 html, body { height:100%; margin:0; font-family:"PT Serif","Times New Roman",Georgia,serif;
               background:#eef1f5; color:#141a22; }
 .sheet { max-width:900px; margin:16px auto 40px; background:#fff; padding:40px 48px;
          box-shadow:0 6px 20px rgba(20,30,50,.12); font-size:16px; line-height:1.5; }
 .sheet h1 { font-size:22px; margin:0 0 6px; }
 .sheet .sub { font-family:"Segoe UI",Arial,sans-serif; font-size:13px; color:#6b7785;
               margin-bottom:22px; }
 .sheet p { margin:0 0 6px; text-align:justify; white-space:pre-wrap; }
 .sheet pre.tbl { font-family:Consolas,"Courier New",monospace; font-size:.82em;
                  white-space:pre-wrap; background:#f7f9fc; border-left:3px solid #cfd8e3;
                  padding:9px 11px; margin:6px 0 10px; color:#1c2733; }
 .sheet table.law { border-collapse:collapse; margin:10px 0 14px; width:100%;
                    font-family:"Segoe UI",Arial,sans-serif; font-size:.8em; }
 .sheet table.law th, .sheet table.law td { border:1px solid #9aa8b8; padding:6px 8px;
                    vertical-align:top; text-align:left; }
 .sheet table.law th { background:#eef2f7; font-weight:700; }
 .sheet table.law tbody tr:nth-child(even) td { background:#fafbfd; }
 .sheet mark { background:#ffe27a; padding:0 2px; border-radius:3px; }
</style></head><body>
<div class="sheet" id="sheet">
  <h1>__LABEL__</h1>
  <div class="sub">официальный текст из базы знаний программы · файл __FILE__ ·
    строк __LINES__</div>
  __BODY__
</div>
<script>
const BASE = __FONT__;
const sheet = document.getElementById('sheet');
let current = BASE;
function apply() {
  sheet.style.fontSize = current + 'px';
  sheet.querySelector('h1').style.fontSize = Math.round(current * 1.4) + 'px';
}
apply();
</script></body></html>"""


def is_table_line(line):
    """Строка похожа на строку таблицы: колонки разделены чертой."""
    return line.count("|") >= 2


def law_table_html(rows, wrap):
    """Настоящая таблица из строк «ячейка|ячейка|ячейка» — как в исходном документе."""
    if not rows:
        return ""
    head_rows, body_rows = [], []
    for number, cells in enumerate(rows):
        if number == 0 or (cells and not cells[0].strip()):
            head_rows.append(cells)
        else:
            body_rows.append(cells)
    if not head_rows:
        head_rows, body_rows = rows[:1], rows[1:]

    def render(cells, tag):
        return "<tr>%s</tr>" % "".join("<%s>%s</%s>" % (tag, wrap(cell), tag)
                                       for cell in cells)

    head = "".join(render(cells, "th") for cells in head_rows)
    body = "".join(render(cells, "td") for cells in body_rows)
    return ('<table class="law"><thead>%s</thead><tbody>%s</tbody></table>'
            % (head, body))


def law_text_body(lines, phrase="", font_size=16):
    """Тело страницы закона: абзацы, настоящие таблицы, подсветка совпадений."""
    import html as _html         # noqa: PLC0415
    import re as _re             # noqa: PLC0415

    needle = " ".join((phrase or "").split())
    pattern = None
    if needle:
        pattern = _re.compile(_re.escape(needle), _re.IGNORECASE)

    def wrap(text):
        escaped = _html.escape(text)
        if pattern is None:
            return escaped
        return pattern.sub(lambda match: "<mark>%s</mark>" % match.group(0), escaped)

    pieces = []
    buffer = []
    table_rows = []
    in_table = False

    def flush_table():
        if buffer:
            pieces.append('<pre class="tbl">%s</pre>' % _html.escape("\n".join(buffer)))
            buffer.clear()

    for number, line in enumerate(lines, 1):
        stripped = line.strip()
        if stripped == "[таблица]":
            flush_table()
            in_table, table_rows = True, []
            continue
        if stripped == "[конец таблицы]":
            pieces.append(law_table_html(table_rows, wrap))
            in_table, table_rows = False, []
            continue
        if in_table:
            cells = [cell.strip() for cell in stripped.split("|")]
            if any(cells):
                table_rows.append(cells)
            continue
        if is_table_line(line):
            buffer.append(line)
            continue
        flush_table()
        if line.strip():
            pieces.append('<p id="line-%d">%s</p>' % (number, wrap(line)))
        else:
            pieces.append('<p id="line-%d">&nbsp;</p>' % number)
    flush_table()
    if in_table and table_rows:
        pieces.append(law_table_html(table_rows, wrap))
    return "\n".join(pieces)


def law_text_page(entry, lines, anchor=0, phrase="", font_size=16):
    """Страница официального текста: шрифт задаёт браузер, поэтому кириллица видна везде."""
    import html as _html         # noqa: PLC0415

    page = (LAW_TEXT_TEMPLATE
            .replace("__LABEL__", _html.escape(entry["label"]))
            .replace("__FILE__", _html.escape(entry["file"]))
            .replace("__LINES__", str(len(lines)))
            .replace("__FONT__", str(max(10, min(30, int(font_size)))))
            .replace("__BODY__", law_text_body(lines, phrase, font_size)))
    if anchor:
        page = page.replace("</body>", "<script>\n"
                            "const jump = document.getElementById('line-%d');\n"
                            "if (jump) { jump.scrollIntoView({block:'start'}); }\n"
                            "</script></body>" % int(anchor))
    return page


def render_law_text(entry, height=760, anchor=0, phrase="", font_size=16):
    """Показать официальный текст закона."""
    show_page(law_text_page(entry, laws.text_lines(entry), anchor, phrase, font_size), height)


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

def document_toolbar(item):
    """Несдвигаемая полоса над документом: шрифт, поиск, «Свернуть/Развернуть».

    Полоса остаётся на месте при прокрутке страницы (липкое положение через CSS),
    поэтому и увеличивать, и искать, и сворачивать можно в любой момент.
    """
    state = st.session_state
    state.setdefault("law_font", 16)
    state.setdefault("law_expanded", True)
    state.setdefault("law_hit_index", 0)
    state.setdefault("law_phrase", "")

    st.markdown(TOOLBAR_STYLE, unsafe_allow_html=True)
    with st.container(key="law_toolbar"):
        row = st.columns([1, 1, 3, 1, 1, 2, 2])
        with row[0]:
            if st.button("−", key="law_font_minus", use_container_width=True,
                         help="меньше шрифт"):
                state["law_font"] = max(10, state["law_font"] - 1)
                st.rerun()
        with row[1]:
            if st.button("+", key="law_font_plus", use_container_width=True,
                         help="больше шрифт"):
                state["law_font"] = min(30, state["law_font"] + 1)
                st.rerun()
        with row[2]:
            phrase = st.text_input("Поиск по документу (слово или фраза)",
                                   value=state["law_phrase"], key="law_search_input",
                                   label_visibility="visible", placeholder="например: дымовых")
        with row[3]:
            if st.button("◀", key="law_prev", use_container_width=True, help="предыдущее"):
                state["law_hit_index"] = max(0, state["law_hit_index"] - 1)
                st.rerun()
        with row[4]:
            if st.button("▶", key="law_next", use_container_width=True, help="следующее"):
                state["law_hit_index"] = state["law_hit_index"] + 1
                st.rerun()
        with row[5]:
            hits = state.get("law_hits") or []
            if phrase.strip():
                if hits:
                    position = min(state["law_hit_index"], len(hits) - 1) + 1
                    st.markdown("**найдено %d** · место %d из %d"
                                % (len(hits), position, len(hits)))
                else:
                    st.markdown("**не найдено** — попробуйте короче или одно слово")
            else:
                st.caption("поиск по всему документу · ё = е, регистр не важен")
        with row[6]:
            toggle_label = ("Свернуть документ" if state["law_expanded"]
                            else "Развернуть документ")
            if st.button(toggle_label, key="law_toggle", use_container_width=True):
                state["law_expanded"] = not state["law_expanded"]
                st.rerun()

    state["law_phrase"] = phrase
    if phrase.strip():
        hits = laws.search(item, phrase)
        state["law_hits"] = hits
        if hits:
            index = min(state["law_hit_index"], len(hits) - 1)
            state["law_hit_index"] = index
            if hits[index]["is_page"]:
                state["law_page"] = hits[index]["position"]
            else:
                state["law_anchor"] = hits[index]["position"]
    else:
        state["law_hits"] = []
        state["law_hit_index"] = 0
    return phrase


@st.cache_data(show_spinner=False, max_entries=60)
def blank_pdf(file_name, number):
    """PDF одного бланка (сборка запоминается: второй раз не пересобираем)."""
    entry = next((запись for запись in laws.CATALOG if запись["file"] == file_name), None)
    return blanks.single_pdf(entry, number) if entry else None


@st.cache_data(show_spinner=False, max_entries=60)
def blank_html(file_name, number):
    """Чистый HTML одного бланка — без панелей и служебных фраз."""
    entry = next((запись for запись in laws.CATALOG if запись["file"] == file_name), None)
    return blanks.single_html(entry, number) if entry else ""


@st.cache_data(show_spinner=False, max_entries=20)
def blank_all_html(file_name):
    """Все приложения одного закона одним файлом."""
    entry = next((запись for запись in laws.CATALOG if запись["file"] == file_name), None)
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
        if st.button("← Ко всем законам", use_container_width=True):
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
                             use_container_width=True):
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
        статистика = blanks.appendices_count(item)
        приложения = blanks.appendix_list(item)
    except Exception as problem:      # noqa: BLE001
        статистика, приложения = {"appendix_count": 0, "with_tables": 0}, []
        st.warning("Бланки не собрались (%s: %s)." % (type(problem).__name__, problem))
    st.caption("Приложений: %d · из них с таблицами: %d. Каждое приложение — лист A4 с рамкой, "
               "шапкой и клетками. Пустые строки в журналах помечены словом «бланк». "
               "Внешних ссылок нет: ничего не открывается наружу."
               % (статистика["appendix_count"], статистика["with_tables"]))
    if приложения:
        # выбор одного бланка: скачивается ровно то, что выбрано
        подписи = ["№ %s — %s%s" % (запись["number"], запись["title"],
                                    "" if запись["has_table"] else " (текст, без таблицы)")
                   for запись in приложения]
        выбран = st.selectbox("Какой бланк нужен", range(len(приложения)),
                              format_func=lambda номер: подписи[номер],
                              key="blank_choose_%s" % item["file"])
        номер = приложения[выбран]["number"]
        готовый_pdf = blank_pdf(item["file"], номер)
        if готовый_pdf:
            st.download_button("Скачать выбранный бланк (PDF) — приложение № %s" % номер,
                               готовый_pdf,
                               file_name=blanks.file_name(item, номер, "pdf"),
                               mime="application/pdf", type="primary",
                               use_container_width=True,
                               key="blank_pdf_%s_%s" % (item["file"], номер))
        else:
            st.download_button("Скачать выбранный бланк (HTML) — приложение № %s" % номер,
                               blank_html(item["file"], номер),
                               file_name=blanks.file_name(item, номер, "html"),
                               mime="text/html", type="primary", use_container_width=True,
                               key="blank_html_%s_%s" % (item["file"], номер))
        with st.expander("Другие варианты скачивания"):
            st.caption("PDF и HTML — один и тот же лист, на бумаге они не различаются. PDF удобнее: "
                       "открывается сразу и печатается без браузера. HTML нужен, если PDF почему-то "
                       "не собрался.")
            два, три = st.columns(2)
            with два:
                st.download_button("Этот же бланк в HTML", blank_html(item["file"], номер),
                                   file_name=blanks.file_name(item, номер, "html"),
                                   mime="text/html", use_container_width=True,
                                   key="blank_html2_%s_%s" % (item["file"], номер))
            with три:
                st.download_button("Все %d приложений сразу" % len(приложения),
                                   blank_all_html(item["file"]),
                                   file_name="%s — приложения.html" % item.get("short", "документ"),
                                   mime="text/html", use_container_width=True,
                                   key="blank_all_%s" % item["file"])
        st.caption("В скачанном файле только сам бланк: номер приложения, заголовок, таблица, "
                   "примечания. Служебных фраз и панелей там нет. Ниже — выбранный лист.")
        show_page(blanks.one_page(item, номер), height=1180)
    else:
        st.info("В комплекте этого документа приложений нет — таблицы идут внутри текста, "
                "их видно в читалке выше.")

    # 5. техническая часть — в конце, как в справочнике
    if not reader_ready:
        st.markdown("#### Реквизиты документа")
        st.dataframe([{"Показатель": name, "Значение": value} for name, value in model["rows"]],
                     use_container_width=True, hide_index=True)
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
        if st.button("◀ лист назад", use_container_width=True, disabled=page <= 1):
            st.session_state["law_page"] = page - 1
            st.rerun()
    with navigation[1]:
        chosen = st.number_input("лист", min_value=1, max_value=max(1, total), value=page,
                                 step=1, label_visibility="collapsed")
        if int(chosen) != page:
            st.session_state["law_page"] = int(chosen)
            st.rerun()
    with navigation[2]:
        if st.button("лист вперёд ▶", use_container_width=True, disabled=page >= total):
            st.session_state["law_page"] = page + 1
            st.rerun()
    with navigation[3]:
        if item["exists"]:
            with open(item["path"], "rb") as handle:
                st.download_button("скачать весь документ (PDF)", handle.read(),
                                   file_name=item["file"], mime="application/pdf",
                                   use_container_width=True)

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
    if result["refusal"]:
        st.warning("В БАЗЕ НЕТ ОТВЕТА — это честный отказ. Система не стала придумывать. "
                   "Что ответила модель: %s" % result["answer"])
    else:
        st.markdown("**Ответ:** %s" % result["answer"])
        st.markdown("**Источник:** %s" % (result["source"] or "(модель не назвала пункт)"))
    st.markdown("**Проверка кодом:** ссылка на пункт — %s · чисел вне базы — %d"
                % ("да" if result["source_ok"] else "НЕТ", len(result["numbers_outside"])))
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
    st.dataframe(rows, use_container_width=True, hide_index=True)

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
        "**Нейро-сотрудник** — помощник обслуживающей организации (УК, ТСЖ). Читает документы, "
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
    st.dataframe(checks, use_container_width=True, hide_index=True)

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
    st.dataframe(rows, use_container_width=True, hide_index=True)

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
    st.dataframe(environment, use_container_width=True, hide_index=True)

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
    """Перейти на страницу карты сайта без перезагрузки."""
    try:
        st.query_params["page"] = key
    except Exception:      # noqa: BLE001
        st.session_state["страница"] = key
    st.rerun()


def page_owner():
    """Собственник: сколько обходится жильё и сходится ли квитанция."""
    st.subheader("Собственник: сколько обходится жильё")
    st.caption("Считает код, формулы — из ПП 354, приложение № 2. Тарифы берутся только из "
               "официальных таблиц (раздел «Тарифы и нормативы»), не из чужих сайтов.")
    вкладки = st.tabs(["Расчёт за месяц", "Сверка квитанции", "Заявление", "Что будет дальше"])
    with вкладки[0]:
        page_calc(short=True, prefix="owner")
    with вкладки[1]:
        st.markdown("**Сверка квитанции** — здесь будет сравнение расчёта с пришедшей бумагой.")
        st.markdown("* нужно **фото или файл квитанции** — поля прочитаем тем же правилом, "
                    "что и в акте (услуга, сумма, период);\n"
                    "* по каждой услуге покажем: по расчёту · в квитанции · разница в рублях;\n"
                    "* расхождение объясним по закону, с номером пункта.")
        st.info("Пока квитанции нет, раздел ждёт образца. Словами его не заполнить — "
                "нужен настоящий файл или фото.")
    with вкладки[2]:
        st.markdown("**Заявление** — готовый бланк по расхождению.")
        st.markdown("Бланки приложений уже собираются: откройте раздел **Бланки приложений** "
                    "на странице закона и скачайте нужный лист (PDF).")
        st.caption("Подстановка чисел из расчёта в бланк — следующий шаг, после сверки.")
    with вкладки[3]:
        st.markdown("* читать квитанцию и сверять её с расчётом;\n"
                    "* подставлять расхождение в заявление и печатать;\n"
                    "* считать перерасчёт за некачественную услугу по приложению № 1 "
                    "(в базе уже есть пункты 14 и 15);\n"
                    "* вести историю начислений по месяцам.")


def page_calc(short=False, prefix="calc"):
    """Расчёт за месяц: одна услуга по формуле закона + дополнительные услуги помещения."""
    st.markdown("### 1. Услуга по счётчику: P = V × T")
    st.caption("Формула из приложения № 2 к Правилам 354, раздел I, пункт 1: "
               "размер платы = объём × тариф.")
    слева, справа = st.columns(2)
    объём = слева.number_input("Объём по счётчику, м³", min_value=0.0, max_value=100000.0,
                               value=5.0, step=0.01, key=prefix + "_volume")
    тариф = справа.number_input("Тариф, ₽ за м³", min_value=0.0, max_value=100000.0,
                                value=0.0, step=0.01, key=prefix + "_tariff")
    if тариф > 0:
        st.success("По формуле: %.2f м³ × %.2f ₽ = **%.2f ₽**" % (объём, тариф, объём * тариф))
    else:
        st.info("Тариф пока 0. Возьмите его из официальной таблицы региона — раздел "
                "**Тарифы и нормативы**. Придумывать тариф нельзя: это деньги.")
    st.markdown("### 2. Дополнительные услуги помещения — отдельный блок")
    st.caption("Это не коммунальные услуги: интернет, антенна, домофон, охрана, парковка. "
               "Блок выделен отдельно и пока не считается — по слову пользователя: "
               "«сейчас ими не занимаемся, сделай заглушку».")
    st.info("**Заглушка.** Здесь появится таблица своих услуг: наименование, сумма, период. "
            "Считать их будем отдельным столбцом, чтобы коммунальные и дополнительные "
            "не смешивались. Пока суммы не вводятся и в итог не входят.")
    коммунальные = объём * тариф
    один, два, три = st.columns(3)
    один.metric("Коммунальная услуга", "%.2f ₽" % коммунальные)
    два.metric("Дополнительные услуги", "не считаются (заглушка)")
    три.metric("Итого по коммунальной услуге", "%.2f ₽" % коммунальные)
    st.caption("Числа складывает код, а не модель: что ввели — то и посчитано. "
               "Полная сумма за месяц появится, когда в расчёт войдут вода, тепло, свет, "
               "газ и содержание жилья — с тарифами из официальных актов.")
    if not short:
        st.caption("Адрес: карта сайта → «Расчёт за месяц».")


@st.cache_data(show_spinner=False, max_entries=8)
def разобрать_квитанцию(содержимое, имя):
    """Файл квитанции → поля и проверки. Временный файл после чтения удаляется.

    Личные данные не сохраняются программой: файл живёт только на время чтения.
    """
    import pathlib                            # noqa: PLC0415
    import tempfile                           # noqa: PLC0415

    суффикс = ".pdf" if str(имя).lower().endswith(".pdf") else ".jpg"
    временный = tempfile.NamedTemporaryFile(delete=False, suffix=суффикс)
    try:
        временный.write(содержимое)
        временный.close()
        текст, _угол = recognition.read_page_best(временный.name)
        if not текст or len(текст.strip()) < 40:
            return None
        return receipt.parse_receipt(текст)
    except Exception:      # noqa: BLE001 — файл не прочитался: покажем понятный отказ
        return None
    finally:
        try:
            os.unlink(временный.name)
        except OSError:
            pass


def page_check():
    """Сверка квитанции: фото или файл → поля → арифметика → вывод."""
    st.subheader("Сверка квитанции")
    st.caption("Фото или файл квитанции → поля → проверка арифметики по каждой услуге. "
               "Личные данные показываются под маской: программа их читает, но не выставляет.")
    загруженный = st.file_uploader("Квитанция: фото (jpg, png) или PDF",
                                   type=("jpg", "jpeg", "png", "pdf"))
    if not загруженный:
        st.info("Пока файла нет. Раньше квитанцию приходилось сверять глазами; теперь — "
                "подсчётом: объём × тариф против суммы в документе.")
        st.markdown("**Что будет считаться проверенным:**\n"
                    "* каждая услуга: объём × тариф = сумма в квитанции (± 2 копейки);\n"
                    "* сумма услуг = итог к оплате (± 2 копейки);\n"
                    "* расхождения покажем отдельной строкой — с ними и идти в заявление.")
        return
    with st.spinner("Читаю квитанцию…"):
        данные = разобрать_квитанцию(загруженный.getvalue(), загруженный.name)
    if данные is None:
        st.error("Не удалось прочитать файл: фотография слишком тёмная, косая или мелкий "
                 "шрифт. Попробуйте снять ровно, при свете, целиком в кадре.")
        return
    поле = данные
    слева, справа = st.columns(2)
    with слева:
        st.markdown("**Сведения о документе**")
        for подпись, ключ in (("Период", "период"), ("Площадь помещения, м²", "площадь_помещения"),
                              ("Проживающих", "проживающих"),
                              ("Площадь дома, м²", "площадь_дома"),
                              ("Всего начислено, ₽", "всего_начислено"),
                              ("Итого к оплате, ₽", "итого_к_оплате"),
                              ("Задолженность, ₽", "задолженность"),
                              ("Последняя оплата, ₽", "последняя_оплата")):
            значение = поле.get(ключ)
            if значение is None:
                continue
            st.markdown("* %s: **%s**" % (подпись, значение))
        if поле.get("лицевой_счёт"):
            st.markdown("* Лицевой счёт: **%s**" % receipt.маска(поле["лицевой_счёт"]))
        if поле.get("адрес"):
            st.markdown("* Адрес: %s…" % str(поле["адрес"])[:26])
    with справа:
        st.markdown("**Услуги и проверка**")
        таблица = receipt.services_table(поле)
        if таблица:
            st.dataframe(таблица, use_container_width=True, hide_index=True)
        else:
            st.caption("Строки услуг не распознались — покажите документ в разделе «Документ».")
    проверки = поле.get("проверки") or {}
    st.divider()
    сходится = проверки.get("итог_сходится")
    if сходится is True:
        st.success("Арифметика квитанции сходится: сумма услуг %.2f ₽ равна итогу %.2f ₽ "
                   "(разница %.2f ₽). Строк услуг: %d, из них проверено по формуле: %d."
                   % (проверки.get("сумма_услуг", 0), проверки.get("итог_в_документе", 0),
                      проверки.get("разница_услуги_против_итога", 0),
                      проверки.get("услуг_найдено", 0),
                      проверки.get("услуг_сходится_объём_на_тариф", 0)))
    elif сходится is False:
        st.warning("Расхождение: сумма услуг %.2f ₽ против итога %.2f ₽, разница **%.2f ₽**. "
                   "Это и есть повод для заявления — число уже посчитано."
                   % (проверки.get("сумма_услуг", 0), проверки.get("итог_в_документе", 0),
                      проверки.get("разница_услуги_против_итога", 0)))
    else:
        st.info("Итог к оплате в документе не распознался — проверка итога не выполнена. "
                "Проверены отдельные услуги: %d из %d."
                % (проверки.get("услуг_сходится_объём_на_тариф", 0),
                   проверки.get("услуг_найдено", 0)))
    st.caption("Дальше: сверить эти числа с расчётом (раздел «Расчёт за месяц») и, если "
               "расхождение есть, открыть «Заявление».")


def page_claim():
    st.subheader("Заявление")
    st.markdown("Заявление пишется по бланку из закона: номер бланка, шапка, поля — всё "
                "берётся из приложений документа.")
    st.markdown("1. Откройте **Законы** → нужный документ → **Бланки и таблицы приложений**.\n"
                "2. Выберите бланк и скачайте PDF.\n"
                "3. Числа из расчёта подставим в поля — это следующий шаг, после сверки квитанции.")
    if st.button("Открыть список законов"):
        go_to_page("laws")


def page_uk():
    """Управляющая компания: начисления, квитанции, обращения."""
    st.subheader("Управляющая компания")
    st.caption("Тот же движок, обратный ход: посчитать, напечатать, разобрать обращение.")
    вкладки = st.tabs(["Начисления", "Квитанции и бланки", "Обращения", "Что будет дальше"])
    with вкладки[0]:
        st.markdown("**Начисления** — расчёт по формулам ПП 354 и тарифам региона.")
        page_calc(short=True, prefix="uk")
    with вкладки[1]:
        st.markdown("**Квитанции и бланки** — листы A4 из приложений законов: журналы, акты, "
                    "паспорта готовности, формы электронного паспорта дома.")
        st.markdown("Скачивание по одному бланку: **Законы** → документ → "
                    "**Бланки и таблицы приложений**.")
        if st.button("Открыть законы и бланки"):
            go_to_page("laws")
    with вкладки[2]:
        st.markdown("**Обращения жителей** — фото заявления или акта → поля → карточка "
                    "документа и срок ответа.")
        st.caption("Распознавание уже работает в разделе «Документ».")
        if st.button("Открыть раздел «Документ»"):
            go_to_page("doc")
    with вкладки[3]:
        st.markdown("* печать квитанции по расчёту;\n"
                    "* сверка «начислено против оплачено»;\n"
                    "* журнал обращений со сроками ответа;")


ОФИЦИАЛЬНЫЕ = (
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
    for название, адрес, пояснение in ОФИЦИАЛЬНЫЕ:
        st.markdown("* [%s](%s) — %s" % (название, адрес, пояснение))
    st.divider()
    st.markdown("**Что вписано в программу сейчас:**")
    st.markdown("| Что | Состояние |\n|---|---|\n"
                "| Формулы расчёта (приложение № 2 ПП 354) | **есть** — 8 разделов, 24 формулы |\n"
                "| Перерасчёт за некачественную услугу (приложение № 1) | **есть** — пункты 14 и 15 |\n"
                "| Тарифы и нормативы региона | **нет** — нужен ваш регион и официальная таблица |\n"
                "| Льготы и компенсации | **нет** — нужен перечень региона |")
    st.info("Назовите город или регион — подберу официальные акты о тарифах и нормативах "
            "и впишу их в программу со ссылками и датами.")


def tree_markup(size="tall", title="Схема сайта", big=False):
    """Схема сайта блоками сверху вниз: главная → ветви → их ветви.

    Зачем защита: 30.11.2026 сайт упал с AttributeError — на сервере в памяти осталась
    старая версия `sitemap.py` без нужной функции, а новый `app.py` её уже звал. Теперь
    отсутствие функции не роняет страницу: покажем кнопки и честную подпись.
    """
    for имя_функции in ("chart_html", "tree_html"):
        сборка = getattr(sitemap, имя_функции, None)
        if not callable(сборка):
            continue
        попытки = ((dict(size=size, title=title, big=big), dict(size=size, title=title), dict(),
                    None) if имя_функции == "chart_html"
                   else (dict(size=size, title=title), dict(), None))
        for аргументы in попытки:
            try:
                return сборка(**аргументы) if аргументы is not None else сборка()
            except TypeError:
                continue
            except Exception:      # noqa: BLE001
                return ""
    return ""


def show_tree(размер="tall", запасной_префикс="дерево", колонок=1, big=False):
    """Показать схему сайта; если её нет — кнопки. True, если схема показана."""
    разметка = tree_markup(size=размер, big=big)
    if разметка:
        st.markdown(разметка, unsafe_allow_html=True)
        return True
    st.caption("Схема недоступна (модуль карты на сервере старой версии) — "
               "вот те же страницы кнопками.")
    map_buttons(columns=колонок, prefix=запасной_префикс)
    return False


def map_buttons(columns=4, prefix="map"):
    """Карта сайта кнопками: работает без рамок и переходов внутри HTML.

    Квадратики-ссылки в HTML не сработали на сайте (рамка запрещает переход),
    поэтому переходы сделаны родными кнопками Streamlit. Каждая подписана номером страницы.
    """
    колонки = st.columns(columns)
    for место, (ключ, номер, название, пояснение, кому) in enumerate(sitemap.PAGES):
        with колонки[место % columns]:
            подпись = "%d · %s" % (номер, название)
            if кому == "ук":
                подпись = "%d · %s (УК)" % (номер, название)
            elif кому == "собственник":
                подпись = "%d · %s (С)" % (номер, название)
            if st.button(подпись, key="%s_%s" % (prefix, ключ), use_container_width=True,
                         help=пояснение):
                go_to_page(ключ)


def page_map():
    """Карта сайта: большое дерево и кнопки перехода (запасной путь)."""
    st.subheader("Карта сайта — дерево")
    st.caption("Дерево от главной вниз. Раскройте узел, нажмите страницу — откроется. "
               "Номер перед названием — номер страницы; УК — управляющая компания, "
               "С — собственник.")
    if not show_tree(размер="tall", запасной_префикс="map_page", колонок=4, big=True):
        st.markdown("**Дерево недоступно — те же страницы кнопками**")
        return
    st.markdown("**Если ссылки не открываются — те же страницы кнопками**")
    map_buttons(columns=4, prefix="map_page_k")


def main():
    # Если в адресе стоит ?page=…, показываем нужный раздел карты сайта.
    страница = current_page()
    if страница and страница != "home":
        страницы = {"map": page_map, "owner": page_owner, "calc": page_calc,
                    "check": page_check, "claim": page_claim, "uk": page_uk,
                    "tariffs": page_tariffs,
                    "doc": tab_document, "laws": tab_laws,
                    "law": tab_laws, "blanks": tab_laws,
                    "glossary": tab_glossary, "about": tab_about}
        рисовать = страницы.get(страница)
        if рисовать is not None:
            шапка = st.columns([3, 1])
            with шапка[0]:
                st.title("Нейро-сотрудник")
            with шапка[1]:
                if st.button("← Карта сайта", use_container_width=True):
                    go_to_page("home")
            рисовать()
            return

    # Если в адресе стоит ?law=…, показываем сразу страницу этого закона:
    # клик по карточке не должен сначала выбрасывать в «Нейро-сотрудник».
    if current_law():
        records = core.load_base()
        item = next((entry for entry in laws.catalog(records)
                     if entry["file"] == current_law()), None)
        if item is not None:
            if st.button("← Ко всем законам · к вопросам по закону"):
                close_law()
            laws_document(records)
            return

    # Слева — заголовок и разделы, справа — дерево сайта (просьба пользователя: справа на главной,
    # примерно 500 × 800 точек, отдельно от левой части).
    набор = schema.load_schema()
    левая, правая = st.columns([1.35, 1], gap="medium")
    with левая:
        st.title("Нейро-сотрудник")
        st.caption("Документы жителей, законы и учёт — на одном экране. "
                   "Локально: движок Ollama и распознавание работают на этом компьютере.")
        if набор.get("имя_набора"):
            st.caption("Набор данных: **%s** · сектор: %s · версия набора %s · ядро версии %s."
                       % (набор.get("имя_набора", "—"), набор.get("сектор", "—"),
                          набор.get("версия_набора", "—"),
                          (набор.get("ядро") or {}).get("версия_ядра", "—")))
        st.caption("**Сборка:** %s · модуль карты версии %s"
                   % (BUILD, getattr(sitemap, "VERSION", "?")))
    with правая:
        if show_tree(размер="tall", запасной_префикс="главная", колонок=1):
            st.caption("Раскройте узел и нажмите страницу — она откроется. "
                       "Если ссылка не сработает, ниже кнопки.")
    # Возврат из закона должен попадать на вкладку «Вопрос по законам», а не на «Документ».
    # Внимание: у st.tabs параметр default принимает НАЗВАНИЕ вкладки (строка), а не номер —
    # на этом сайте один раз упало с StreamlitValueError. Если версия Streamlit старее и
    # параметра нет, просто рисуем вкладки как обычно.
    названия = ["Документ", "Вопрос по законам", "Собственник", "Управляющая компания",
                "Тарифы", "Сокращения", "О приложении", "Карта сайта"]
    нужная = "Вопрос по законам" if st.session_state.pop("вкладка_законы", False) else None
    контейнеры = None
    if нужная:
        try:
            контейнеры = st.tabs(названия, default=нужная)
        except Exception:      # noqa: BLE001 — старая версия Streamlit: без выбора вкладки
            контейнеры = None
    if контейнеры is None:
        контейнеры = st.tabs(названия)
        if нужная:
            st.caption("Кнопка «← Ко всем законам» вернула вас сюда: откройте вкладку "
                       "**Вопрос по законам** — там список законов.")
    (document_tab, laws_tab, owner_tab, uk_tab, tariffs_tab, glossary_tab, about_tab,
     map_tab) = контейнеры
    with document_tab:
        tab_document()
    with laws_tab:
        tab_laws()
    with owner_tab:
        page_owner()
    with uk_tab:
        page_uk()
    with tariffs_tab:
        page_tariffs()
    with glossary_tab:
        tab_glossary()
    with about_tab:
        tab_about()


main()








