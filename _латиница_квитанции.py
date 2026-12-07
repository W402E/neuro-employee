# -*- coding: utf-8 -*-
"""Аудит 07.12.2026, пункт 3 (окончание): ключи данных квитанции — латиницей.

Меняются только строковые ключи словаря, который отдаёт receipt.parse_receipt,
и те же ключи в app.py. Подписи на экране (русские) не трогаются.
"""
import io

PAIRS = [
    ('"период"', '"period"'),
    ('"лицевой_счёт"', '"account"'),
    ('"адрес"', '"address"'),
    ('"площадь_помещения"', '"area_room"'),
    ('"проживающих"', '"residents"'),
    ('"площадь_дома"', '"area_house"'),
    ('"всего_начислено"', '"charged_total"'),
    ('"итого_к_оплате"', '"payable_total"'),
    ('"задолженность"', '"debt"'),
    ('"аванс"', '"advance"'),
    ('"последняя_оплата"', '"last_payment"'),
    ('"дата_оплаты"', '"date_paid"'),
    ('"услуги"', '"services"'),
    ('"проверки"', '"checks"'),
    ('"единица"', '"unit"'),
    ('"объём"', '"volume"'),
    ('"тариф"', '"tariff"'),
    ('"сумма"', '"amount"'),
    ('"проверено"', '"verified"'),
    ('"тариф_из_прошлой"', '"tariff_from_previous"'),
    ('"строка"', '"line"'),
    ('"услуг_найдено"', '"services_found"'),
    ('"услуг_сходится_объём_на_тариф"', '"services_consistent"'),
    ('"сумма_услуг"', '"services_total"'),
    ('"итог_в_документе"', '"document_total"'),
    ('"разница_услуги_против_итога"', '"difference"'),
    ('"итог_сходится"', '"total_consistent"'),
]


def patch(path):
    source = io.open(path, encoding="utf-8").read()
    for old, new in PAIRS:
        if old in source:
            source = source.replace(old, new)
    io.open(path, "w", encoding="utf-8", newline="\n").write(source)
    print("поправлен", path)


patch("receipt.py")
patch("app.py")
