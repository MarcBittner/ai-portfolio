import copy

from conftest import needs_ocr

from poerp.data import MAILS
from poerp.pdfgen import make_pdf
from poerp.reader import read


def doc(mail: str) -> dict:
    return read(make_pdf(MAILS[mail][1]))


def cells(d: dict) -> list:
    return [[line[k]["text"] for k in ("item", "qty", "unit", "price")] for line in d["lines"]]


def printed(mail: str) -> list:
    return [[item, str(qty), unit, price] for item, qty, unit, price in MAILS[mail][1]["lines"]]


def test_table_over_two_pages_gives_each_line_once_and_keeps_its_place():
    d = doc("m1")
    assert d["pages"] == 2
    assert cells(d) == printed("m1")
    assert {line["item"]["page"] for line in d["lines"]} == {1, 2}
    assert d["po"]["text"] == "BH-4471" and d["date"]["iso"] == "2026-12-30"
    assert d["customer"]["code"] == "H1"
    x0, y0, x1, y1 = d["lines"][6]["price"]["box"]
    assert 0 < x0 < x1 < 1 and 0 < y0 < y1 < 1


def test_each_table_layout_is_read():
    for mail in ("m2", "m4", "m5", "m7"):
        d = doc(mail)
        assert cells(d) == printed(mail), mail
        assert d["total"]["text"] and d["po"]["text"] == MAILS[mail][1]["po"]
    assert doc("m4")["revision"] == 2 and doc("m2")["revision"] == 1
    assert doc("m5")["date"]["iso"] == "2026-12-29"


def test_a_layout_without_a_table_is_not_guessed():
    d = doc("m8")
    assert d["lines"] == [] and d["problem"] == "layout"


def test_a_scan_without_ocr_is_held_whole(monkeypatch):
    monkeypatch.setattr("poerp.reader.shutil.which", lambda name: None)
    d = doc("m6")
    assert d["problem"] == "no_text" and d["lines"] == []


@needs_ocr
def test_a_scan_is_read_by_ocr():
    d = doc("m6")
    assert d["source"] == "ocr"
    assert cells(d) == printed("m6")


def test_a_missing_po_number_is_not_invented():
    order = copy.deepcopy(MAILS["m2"][1])
    order["po"] = ""
    assert read(make_pdf(order))["po"] is None


def test_a_missing_po_number_on_a_two_page_order_is_not_taken_from_the_page_two_note():
    order = copy.deepcopy(MAILS["m1"][1])
    order["po"] = ""
    assert read(make_pdf(order))["po"] is None
