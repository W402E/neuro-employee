# -*- coding: utf-8 -*-
"""Генератор синтетического корпуса для этапа 2.

Запуск из корня проекта:
    python tools\\make_corpus.py
Результат: tests/corpus/ (документы, manifest.json, ground_truth/*.json).
Сидинг фиксирован (SEED); повторная генерация в том же окружении даёт те же байты.
Все документы синтетические: вымышленные организации, адреса и реквизиты.
"""
import json
import random
import sys
from pathlib import Path

import cv2
import numpy as np
import pymupdf as fitz
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
CORPUS = ROOT / "tests" / "corpus"
FONT = ROOT / "tools" / "fonts" / "DejaVuSansMono.ttf"
SEED = 20261215

MONTHS = ["Январь", "Февраль", "Март", "Апрель", "Май", "Июнь",
          "Июль", "Август", "Сентябрь", "Октябрь", "Ноябрь", "Декабрь"]
RECIPIENTS = ["ООО «Демо-Сервис»", "ООО «Учебный дом»",
              "ООО «Пример-УК»", "ТСЖ «Тестовый двор»"]
ADDRESSES = ["г. Примерск, ул. Тестовая, д. 1, кв. 2",
             "г. Примерск, ул. Тестовая, д. 2, кв. 3",
             "г. Примерск, ул. Учебная, д. 7, кв. 14",
             "г. Примерск, ул. Образцовая, д. 4, кв. 8"]
AMOUNTS = [1234.56, 2494.71, 777.00, 12345.67, 101.05, 3200.40,
           555.55, 899.90, 120.00, 4500.10, 87.65, 2718.28]
FIELD_ORDER = ("recipient", "inn", "kpp", "account", "total", "period", "address")


def money(value):
    return "{:,.2f}".format(value).replace(",", " ").replace(".", ",")


def make_values(index, bad_inn=False, bad_ogrn=False, bad_bik=False, missing=()):
    values = {
        "recipient": RECIPIENTS[index % len(RECIPIENTS)],
        "inn": "0000000001" if bad_inn else "0000000000",
        "kpp": "000001001",
        "account": "40702810000000000000",
        "total": AMOUNTS[index % len(AMOUNTS)],
        "period": MONTHS[index % len(MONTHS)] + " 2026",
        "address": ADDRESSES[index % len(ADDRESSES)],
        "bik": "050000000" if bad_bik else "040000000",
        "ogrn": "0000000000001" if bad_ogrn else "0000000000000",
    }
    for key in missing:
        values.pop(key, None)
    return values


def expected_codes(values):
    result = []
    for code, key in (("ИНН", "inn"), ("КПП", "kpp"), ("БИК", "bik"), ("ОГРН", "ogrn")):
        if key not in values:
            continue
        value = values[key]
        if code == "ИНН":
            valid = value == "0000000000"
        elif code == "КПП":
            valid = True
        elif code == "БИК":
            valid = value == "040000000"
        else:
            valid = value == "0000000000000"
        result.append({"code": code, "value": value, "valid": valid})
    return result


def ground_fields(values):
    result = {}
    for field in FIELD_ORDER:
        if field not in values:
            continue
        value = values[field]
        if field == "total":
            value = money(value)
        result[field] = {"value": value, "page": 1, "bbox": None}
    return result


def text_lines(values):
    lines = []
    period = values.get("period")
    lines.append("Квитанция за " + period.lower() if period else "Квитанция")
    if "recipient" in values:
        lines.append("Получатель: " + values["recipient"])
    code_line = []
    if "inn" in values:
        code_line.append("ИНН " + values["inn"])
    if "kpp" in values:
        code_line.append("КПП " + values["kpp"])
    if code_line:
        lines.append(" ".join(code_line))
    if "account" in values:
        lines.append("Р/с " + values["account"])
    bank = "Банк: Демо-Банк"
    if "bik" in values:
        bank += ", БИК " + values["bik"]
    lines.append(bank)
    if "ogrn" in values:
        lines.append("ОГРН " + values["ogrn"])
    if "address" in values:
        lines.append("Адрес: " + values["address"])
    if "total" in values:
        lines.append("Итого к оплате: " + money(values["total"]))
    return lines


def zero_metadata(document):
    document.set_metadata({
        "title": "Синтетический документ",
        "author": "make_corpus.py",
        "creator": "EIW diploma corpus",
        "producer": "make_corpus.py",
        "creationDate": "D:20260101000000Z",
        "modDate": "D:20260101000000Z",
    })


def write_pdf(path, lines, layout):
    path.parent.mkdir(parents=True, exist_ok=True)
    document = fitz.open()
    page = document.new_page(width=595, height=842)
    page.insert_font(fontname="F0", fontfile=str(FONT))

    if layout in (5, 7):                       # две колонки
        half = (len(lines) + 1) // 2
        columns = ((lines[:half], 30), (lines[half:], 315))
        size, line_height = (9.5, 17) if layout == 7 else (10.0, 18)
        for column, x in columns:
            y = 70
            for line in column:
                page.insert_text((x, y), line, fontname="F0", fontsize=size)
                y += line_height
    else:
        settings = {
            0: (45, 72, 11.0, 18),
            1: (70, 90, 10.5, 20),
            2: (40, 60, 12.0, 19),
            3: (45, 80, 11.0, 18),
            4: (90, 80, 10.0, 18),
            6: (50, 60, 9.5, 15),
            8: (50, 95, 10.5, 18),
            9: (60, 100, 10.0, 19),
        }
        x, y, size, line_height = settings.get(layout, (45, 72, 11.0, 18))
        for line in lines:
            page.insert_text((x, y), line, fontname="F0", fontsize=size)
            y += line_height
        if layout == 9:
            page.draw_rect(fitz.Rect(40, 60, 555, 780), color=(0.4, 0.4, 0.4), width=1)
    zero_metadata(document)
    document.save(str(path), garbage=3, deflate=True, no_new_id=True, reproducible=True)
    document.close()


def qr_png(payload):
    encoder = cv2.QRCodeEncoder_create()
    matrix = encoder.encode(payload)
    matrix = (matrix > 0).astype(np.uint8) * 255
    matrix = np.kron(matrix, np.ones((10, 10), dtype=np.uint8))
    matrix = cv2.copyMakeBorder(matrix, 40, 40, 40, 40, cv2.BORDER_CONSTANT, value=255)
    ok, buffer = cv2.imencode(".png", matrix)
    if not ok:
        raise RuntimeError("не удалось собрать QR")
    return buffer.tobytes()


def qr_payload(values):
    cents = int(round(values["total"] * 100))
    return ("ST00012|Name=%s|PayeeINN=%s|KPP=%s|PersonalAcc=%s|Sum=%d|Address=%s"
            % (values["recipient"], values["inn"], values["kpp"],
               values["account"], cents, values["address"]))


def write_qr_pdf(path, lines, values):
    path.parent.mkdir(parents=True, exist_ok=True)
    document = fitz.open()
    page = document.new_page(width=595, height=842)
    page.insert_font(fontname="F0", fontfile=str(FONT))
    y = 70
    for line in lines:
        page.insert_text((45, y), line, fontname="F0", fontsize=10.5)
        y += 18
    page.insert_image(fitz.Rect(420, 610, 550, 740), stream=qr_png(qr_payload(values)))
    zero_metadata(document)
    document.save(str(path), garbage=3, deflate=True, no_new_id=True, reproducible=True)
    document.close()


def draw_page(lines, width, height, margin, font_size, line_height):
    image = Image.new("RGB", (width, height), "white")
    draw = ImageDraw.Draw(image)
    font = ImageFont.truetype(str(FONT), font_size)
    y = margin
    for line in lines:
        draw.text((margin, y), line, font=font, fill=(20, 20, 20))
        y += line_height
    return image


def add_noise(image, seed):
    rng = np.random.default_rng(seed)
    array = np.asarray(image, dtype=np.float32)
    array = array + rng.normal(0, 12, array.shape)
    array = np.clip(array, 0, 255).astype(np.uint8)
    return Image.fromarray(array)


def save_jpeg(image, path, quality=88):
    path.parent.mkdir(parents=True, exist_ok=True)
    image.save(path, "JPEG", quality=quality, optimize=True)


def warp_perspective(image, strength=30):
    array = np.asarray(image)
    height, width = array.shape[:2]
    source = np.float32([[0, 0], [width - 1, 0], [width - 1, height - 1], [0, height - 1]])
    target = np.float32([[strength, strength // 2],
                         [width - 1 - strength // 2, 0],
                         [width - 1, height - 1 - strength // 3],
                         [strength // 2, height - 1]])
    matrix = cv2.getPerspectiveTransform(source, target)
    warped = cv2.warpPerspective(array, matrix, (width, height),
                                 borderMode=cv2.BORDER_CONSTANT, borderValue=(255, 255, 255))
    return Image.fromarray(warped)


def rotate_image(image, angle):
    array = np.asarray(image)
    height, width = array.shape[:2]
    matrix = cv2.getRotationMatrix2D((width / 2, height / 2), angle, 1.0)
    rotated = cv2.warpAffine(array, matrix, (width, height),
                             borderMode=cv2.BORDER_CONSTANT, borderValue=(255, 255, 255))
    return Image.fromarray(rotated)


def add_shadow(image, dark=0.55):
    array = np.asarray(image, dtype=np.float32)
    height = array.shape[0]
    gradient = np.linspace(dark, 1.0, height, dtype=np.float32)[:, None, None]
    return Image.fromarray(np.clip(array * gradient, 0, 255).astype(np.uint8))


def write_gt(doc_id, category, values, notes, *, outcome="ok", error=None,
             group=None):
    fields = ground_fields(values) if values is not None else {}
    data = {
        "doc_id": doc_id,
        "type": category,
        "group": group or ("text" if category in ("pdf_text", "incomplete", "qr") else category),
        "pages": 1,
        "fields": fields,
        "codes": expected_codes(values) if values is not None else [],
        "expected_citations": [],
        "expected_outcome": outcome,
        "expected_error": error,
        "notes": notes,
    }
    target = CORPUS / "ground_truth" / (doc_id + ".json")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def build(out=None):
    global CORPUS
    old = CORPUS
    target_root = Path(out) if out else CORPUS
    CORPUS = target_root
    random.seed(SEED)
    documents = []

    def add(doc_id, category, relative, values, notes, **kwargs):
        documents.append({
            "doc_id": doc_id,
            "category": category,
            "group": kwargs.get("group") or ("text" if category in ("pdf_text", "incomplete", "qr") else category),
            "file": relative,
            "outcome": kwargs.get("outcome", "ok"),
        })
        write_gt(doc_id, category, values, notes, **kwargs)

    # 1. 10 PDF с текстовым слоем.
    for number in range(1, 11):
        values = make_values(number, bad_inn=(number == 4), bad_ogrn=(number == 7))
        lines = text_lines(values)
        filename = "pdf_text/pdf_text_%02d.pdf" % number
        write_pdf(target_root / filename, lines, number - 1)
        add("pdf_text_%02d" % number, "pdf_text", filename, values,
            "10 PDF с текстовым слоем; макет %d; шрифт DejaVu Sans Mono" % (number - 1))

    # 2. 8 сканов: 300 и 150 dpi, с шумом и без.
    for number in range(1, 9):
        dpi = 300 if number <= 4 else 150
        clean = number in (1, 3, 5, 7)
        values = make_values(100 + number, bad_inn=(number == 2))
        lines = text_lines(values)
        if dpi == 300:
            size, margin, line_height = 44, 220, 86
            width, height = 2480, 3508
        else:
            size, margin, line_height = 22, 110, 43
            width, height = 1240, 1754
        image = draw_page(lines, width, height, margin, size, line_height)
        if not clean:
            image = add_noise(image, SEED + number)
        filename = "scans/scan_%d_%02d_%s.jpg" % (dpi, number, "clean" if clean else "noisy")
        save_jpeg(image, target_root / filename)
        add("scan_%d_%02d" % (dpi, number), "scan", filename, values,
            "скан %d dpi, %s" % (dpi, "без шума" if clean else "с шумом"))

    # 3. 6 фото с перспективой, тенями и наклоном.
    for number in range(1, 7):
        values = make_values(200 + number)
        lines = text_lines(values)
        image = draw_page(lines, 1000, 1414, 90, 19, 31)
        if number in (1, 4, 6):
            image = warp_perspective(image, 20 + number * 3)
        if number in (2, 5, 6):
            image = rotate_image(image, -2.5 + number * 0.6)
        if number in (3, 4, 6):
            image = add_shadow(image, 0.58)
        filename = "photos/photo_%02d.jpg" % number
        save_jpeg(image, target_root / filename, quality=84)
        add("photo_%02d" % number, "photo", filename, values,
            "фото: перспектива/наклон/тень — вариант %d" % number)

    # 4. 3 документа с QR (PDF с текстовым слоем и QR).
    for number in range(1, 4):
        values = make_values(300 + number)
        lines = text_lines(values)
        filename = "qr/qr_%02d.pdf" % number
        write_qr_pdf(target_root / filename, lines, values)
        add("qr_%02d" % number, "qr", filename, values,
            "QR-код ЖКХ (ST00012) в PDF; поле должно браться из QR")

    # 5. 3 неполных документа.
    missing_sets = [
        ("incomplete_01", ("kpp", "total")),
        ("incomplete_02", ("recipient", "account")),
        ("incomplete_03", ("address", "inn")),
    ]
    for number, (doc_id, missing) in enumerate(missing_sets, 1):
        values = make_values(400 + number, missing=missing)
        filename = "incomplete/%s.pdf" % doc_id
        write_pdf(target_root / filename, text_lines(values), 2 + number)
        add(doc_id, "incomplete", filename, values,
            "неполный документ; нет полей: " + ", ".join(missing))

    # 6. 2 повреждённых/неподдерживаемых.
    damaged_path = target_root / "damaged" / "damaged_01.pdf"
    damaged_path.parent.mkdir(parents=True, exist_ok=True)
    damaged_path.write_bytes(b"%PDF-1.4\n1 0 obj\n<< /Type /Catalog >>\n")
    add("damaged_01", "damaged", "damaged/damaged_01.pdf", None,
        "пустой/неполный PDF без страниц: ожидается отказ empty_pdf",
        outcome="reject", error="empty_pdf")
    unsupported_path = target_root / "damaged" / "damaged_02.bin"
    unsupported_path.write_bytes(b"\x00\x01\x02 unsupported synthetic payload")
    add("damaged_02", "damaged", "damaged/damaged_02.bin", None,
        "неподдерживаемый файл: ожидается отказ unsupported_type",
        outcome="reject", error="unsupported_type")

    # 7. 2 документа не того типа.
    wrong_text = target_root / "wrong_type" / "wrong_01.txt"
    wrong_text.parent.mkdir(parents=True, exist_ok=True)
    wrong_text.write_text("Это просто текст, а не документ.\n", encoding="utf-8")
    add("wrong_type_01", "wrong_type", "wrong_type/wrong_01.txt", None,
        "текст вместо документа: ожидается отказ unsupported_type",
        outcome="reject", error="unsupported_type")
    wrong_csv = target_root / "wrong_type" / "wrong_02.csv"
    wrong_csv.write_text("поле;значение\nодно;1\nдва;2\n", encoding="utf-8")
    add("wrong_type_02", "wrong_type", "wrong_type/wrong_02.csv", None,
        "таблица вместо документа: ожидается отказ unsupported_type",
        outcome="reject", error="unsupported_type")

    manifest = {
        "seed": SEED,
        "description": "Синтетический корпус ЖКХ-документов; без реальных персональных данных",
        "counts": {
            "pdf_text": 10, "scan": 8, "photo": 6, "qr": 3,
            "incomplete": 3, "damaged": 2, "wrong_type": 2,
            "total": len(documents),
        },
        "documents": documents,
    }
    (target_root / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    CORPUS = old
    return manifest


def main():
    if "--out" in sys.argv:
        out = sys.argv[sys.argv.index("--out") + 1]
    else:
        out = None
    manifest = build(out)
    print("Корпус: %s" % (out or CORPUS))
    print("Документов:", manifest["counts"]["total"])
    for key, value in manifest["counts"].items():
        if key != "total":
            print("  %-12s %d" % (key, value))


if __name__ == "__main__":
    main()
