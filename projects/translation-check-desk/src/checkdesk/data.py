"""Made-up documents, glossary, reference data and two recorded readers. No real person or office record."""


def with_check_digit(stem: str) -> str:
    total = 0
    for i, d in enumerate(reversed([int(c) for c in stem if c.isdigit()])):
        d = d * 2 if i % 2 == 0 else d
        total += d - 9 if d > 9 else d
    return f"{stem}-{(10 - total % 10) % 10}"


KR_NO = with_check_digit("BR-2014-48213")
JP_NO = with_check_digit("KS-1987-30518")
ES_NO = with_check_digit("VX-2020-77140")
FR_NO = with_check_digit("DP-2016-09362")


def f(key, label, label_src, kind, src, out):
    return {"key": key, "label": label, "label_src": label_src, "kind": kind, "src": src, "out": out}


DOCS = [
    {"id": "kr-birth", "title": "Birth certificate", "lang": "Korean", "scan": "Phone photo, slight tilt", "intake_name": "Kim Ha-neul", "fields": [
        f("type", "Document", "문서", "text", "출생증명서", "Birth certificate"),
        f("name", "Name", "성명", "name", "김하늘", "Kim Ha-neul"),
        f("born", "Date of birth", "출생일", "date", "2014년 3월 7일", "March 7, 2014"),
        f("place", "Place of birth", "출생지", "place", "부산광역시", "Busan"),
        f("number", "Certificate number", "등록번호", "id", KR_NO, KR_NO),
        f("issuer", "Issued by", "발급기관", "text", "해운대구청장", "Head of Haeundae District Office"),
    ]},
    {"id": "jp-register", "title": "Family register extract", "lang": "Japanese", "scan": "Handwritten, faded copy", "intake_name": "Sato Misaki", "fields": [
        f("type", "Document", "書類", "text", "戸籍抄本", "Extract of family register"),
        f("name", "Name", "氏名", "name", "佐藤美咲", "Sato Misaki"),
        f("born", "Date of birth", "生年月日", "date", "昭和62年11月3日", "November 3, 1987"),
        f("married", "Date of marriage", "婚姻日", "date", "平成２３年５月２１日", "May 21, 2011"),
        f("place", "Registered domicile", "本籍", "place", "大阪府堺市", "Sakai, Osaka Prefecture"),
        f("number", "Extract number", "番号", "id", JP_NO, JP_NO),
    ]},
    {"id": "es-vaccine", "title": "Vaccination record", "lang": "Spanish", "scan": "Flatbed scan, stamp over text", "intake_name": "Lucía Ferrer Ibáñez", "fields": [
        f("name", "Name", "Nombre", "name", "Lucía Ferrer Ibáñez", "Lucía Ferrer Ibáñez"),
        f("born", "Date of birth", "Fecha de nacimiento", "date", "04/09/2019", "September 4, 2019"),
        f("vaccine", "Vaccine", "Vacuna", "text", "Triple vírica, dosis 1", "MMR (measles, mumps, rubella), dose 1"),
        f("dose", "Amount given", "Cantidad", "text", "0,5 ml", "0.5 ml"),
        f("given", "Date given", "Fecha", "date", "11/09/2020", "September 11, 2020"),
        f("number", "Record number", "Registro", "id", ES_NO, ES_NO),
    ]},
    {"id": "fr-diploma", "title": "University diploma", "lang": "French", "scan": "Clean scan", "intake_name": "Julien Marchand", "fields": [
        f("name", "Name", "Nom", "name", "Julien Marchand", "Julien Marchand"),
        f("award", "Award", "Diplôme", "text", "Licence de droit", "Bachelor's degree in Law"),
        f("date", "Date awarded", "Délivré le", "date", "12 juillet 2016", "July 12, 2016"),
        f("grade", "Grade", "Note", "text", "14,5/20", "14.5/20"),
        f("place", "City", "Ville", "place", "Lyon", "Lyon"),
        f("number", "Diploma number", "Numéro", "id", FR_NO, FR_NO),
    ]},
]

GLOSSARY = [
    ("Korean", "출생증명서", "birth certificate"),
    ("Korean", "구청장", "District Office"),
    ("Japanese", "戸籍", "family register"),
    ("Japanese", "府", "Prefecture"),
    ("Spanish", "Triple vírica", "MMR"),
    ("French", "Licence", "Bachelor's degree"),
]

PLACES = {"부산광역시": "Busan", "大阪府堺市": "Sakai, Osaka Prefecture", "Lyon": "Lyon"}

# (document, field): (what the reader read, what it translated, its confidence). Fields not listed are read and translated correctly.
READERS = {
    "current": {"name": "Reader in use", "errors": {
        ("kr-birth", "number"): (KR_NO.replace("48213", "43213"), KR_NO.replace("48213", "43213"), 0.90),
        ("jp-register", "born"): ("昭和62年11月3日", "November 3, 1988", 0.92),
        ("jp-register", "place"): ("大阪府塀市", "Hei City, Osaka", 0.54),
        ("es-vaccine", "born"): ("04/09/2019", "April 9, 2019", 0.97),
        ("es-vaccine", "dose"): ("0,5 ml", "5 ml", 0.95),
        ("fr-diploma", "award"): ("Licence de droit", "License in Law", 0.96),
    }, "conf": {("kr-birth", "issuer"): 0.78, ("jp-register", "name"): 0.71, ("es-vaccine", "number"): 0.83}},
    "candidate": {"name": "Candidate reader", "errors": {
        ("kr-birth", "name"): ("김하능", "Kim Ha-neung", 0.96),
        ("jp-register", "born"): ("昭和62年11月3日", "November 3, 1988", 0.93),
        ("jp-register", "place"): ("大阪府塀市", "Hei City, Osaka", 0.62),
    }, "conf": {("jp-register", "name"): 0.80}},
}


def reading(doc: dict, field: dict, reader: str) -> dict:
    r = READERS[reader]
    k = (doc["id"], field["key"])
    read, out, conf = r["errors"].get(k, (field["src"], field["out"], r["conf"].get(k, 0.98)))
    return {"read": read, "out": out, "conf": conf}
