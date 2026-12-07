# -*- coding: utf-8 -*-
"""Титульный лист закона в размере страницы PDF (28.11.2026).

Слово пользователя: «титульный лист оформить в стандартном размере, чтобы был похож на страницу
PDF — с названием, как положено, с гербом и флагом России».

Что делает: собирает отдельную страницу A4 (210×297 мм → на экране 794×1123 точек при 96 dpi),
на ней — белый лист с полями, герб, флаг России (три полосы, рисуются стилями — без картинок),
издатель, вид документа, дата и номер, название, редакция, при необходимости «принят кем»,
внизу — пояснение и № листа.
"""
import html as html_module

import laws

A4_WIDTH = 794          # 210 мм при 96 точках на дюйм
A4_HEIGHT = 1123        # 297 мм при 96 точках на дюйм

PAGE = """<!DOCTYPE html><html lang="ru"><head><meta charset="utf-8">
<title>__LABEL__</title>
<style>
 * { box-sizing: border-box; }
 html, body { margin: 0; background: #dfe3e9;
   font-family: "PT Serif", "Times New Roman", Georgia, serif; color: #101820; }
 .stage { padding: 12px; display: flex; justify-content: center; }
 .page { position: relative; flex: 0 0 auto; width: __W__px; min-height: __H__px; background: #ffffff;
   box-shadow: 0 6px 22px rgba(20,30,50,.18); padding: 46px 62px 40px;
   display: flex; flex-direction: column; }
 .blank { flex: 1; border: 3px double #24313f; padding: 26px 30px 20px;
   display: flex; flex-direction: column; align-items: center; text-align: center; }
 .emblem { width: 104px; height: auto; display: block; margin: 4px auto 10px; }
 .flag { width: 96px; height: 64px; margin: 0 auto 14px; border: 1px solid #b9c2cc; }
 .flag div { height: 33.33%; }
 .flag .white { background: #ffffff; }
 .flag .blue { background: #0039a6; }
 .flag .red { background: #d52b1e; }
 .issuer { font-size: 12.5px; letter-spacing: .07em; text-transform: uppercase;
   line-height: 1.4; margin: 0 0 12px; max-width: 460px; }
 .rule { border: 0; border-top: 2px solid #24313f; width: 58%; margin: 6px auto 14px; }
 .doctype { font-size: 24px; font-weight: 700; letter-spacing: .18em; margin: 4px 0 6px; }
 .dateline { font-size: 15px; margin: 0 0 16px; }
 .title { font-size: 16.5px; font-weight: 700; text-transform: uppercase; line-height: 1.45;
   margin: 0 0 12px; max-width: 520px; }
 .revision { font-size: 13.5px; color: #33404e; margin: 0 0 10px; }
 .adopted { font-size: 12.5px; color: #33404e; margin: 0 0 12px; line-height: 1.45;
   max-width: 480px; }
 .spacer { flex: 1; }
 .place { font-size: 14px; margin: 6px 0 0; }
 .footer { font-size: 10.5px; color: #6b7785; border-top: 1px solid #c8cecf; padding-top: 8px;
   margin-top: 14px; line-height: 1.4; font-family: "Segoe UI", Arial, sans-serif; }
 .sheet-no { text-align: right; font-size: 10px; color: #8a94a0; margin-top: 6px;
   font-family: "Segoe UI", Arial, sans-serif; }
</style></head><body>
<div class="stage">
  <div class="page">
    <div class="blank">
      __EMBLEM__
      <div class="flag" title="Флаг Российской Федерации">
        <div class="white"></div><div class="blue"></div><div class="red"></div>
      </div>
      <div class="issuer">__ISSUER__</div>
      <hr class="rule">
      <div class="doctype">__DOCTYPE__</div>
      <div class="dateline">__DATELINE__</div>
      <div class="title">__TITLE__</div>
      <div class="revision">__REVISION__</div>
      <div class="adopted">__ADOPTED__</div>
      <div class="spacer"></div>
      <div class="place">__PLACE__</div>
    </div>
    <div class="footer">Титульный лист собран программой «Нейро-сотрудник» по официальному
      тексту документа из комплекта (файл __FILE__). Ниже — документ, оглавление,
      печатные формы и реквизиты.</div>
    <div class="sheet-no">лист 1</div>
  </div>
</div>
</body></html>"""


def title_page(entry, model):
    """Титульный лист в размере страницы PDF: герб, флаг, название, дата, редакция."""
    emblem_url = laws.emblem_data_url()
    emblem = ('<img class="emblem" src="%s" alt="Государственный герб Российской Федерации">'
              % emblem_url) if emblem_url else ""
    issuer = html_module.escape(model["issuer"] or "Российская Федерация")
    doc_type = html_module.escape((model["doc_type"] or "Документ").upper())
    number = html_module.escape(model["number"] or "б/н")
    date = html_module.escape(model["date"] or "")
    dateline = ("от %s г. № %s" % (date, number)) if date else ("№ %s" % number)
    title = html_module.escape(model["title"] or entry["label"])
    revision = ("в редакции от %s г." % html_module.escape(model["revision"])
                if model["revision"] else "")
    adopted = ""
    for name, value in model["rows"]:
        if name == "Кем принят (издан)" and value and "не указано" not in value \
                and ("Думой" in value or "Советом Федерации" in value):
            adopted = "Принят: " + html_module.escape(value)
    # Место издания: у федеральных органов документы печатаются в Москве. Раньше ставилось
    # только по слову «Правительство», и приказы Минэнерго и Минстроя оставались без места.
    FEDERAL_BODIES = ("Правительство", "Министер", "Государственный комитет",
                   "Федеральное агентство", "Федеральная служба")
    place_of_issue = "Москва" if any(word in (model["issuer"] or "")
                                    for word in FEDERAL_BODIES) else ""
    place = place_of_issue
    if not place:
        place = html_module.escape(date[-4:] + " г." if date else "")
    return (PAGE
            .replace("__W__", str(A4_WIDTH))
            .replace("__H__", str(A4_HEIGHT))
            .replace("__LABEL__", html_module.escape(entry["label"]))
            .replace("__EMBLEM__", emblem)
            .replace("__ISSUER__", issuer)
            .replace("__DOCTYPE__", doc_type)
            .replace("__DATELINE__", dateline)
            .replace("__TITLE__", title)
            .replace("__REVISION__", revision)
            .replace("__ADOPTED__", adopted)
            .replace("__PLACE__", place)
            .replace("__FILE__", html_module.escape(entry["file"])))
