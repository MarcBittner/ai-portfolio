import io
from decimal import Decimal as D

import openpyxl
import pytest

from pricefile.grid import money, parse


@pytest.mark.parametrize(("text", "value"), [
    ("$1,249.50", "1249.50"), ("1.249,50", "1249.50"), ("89,95", "89.95"), ("1,249", "1249"), ("USD 12", "12"),
    ("  84.0 ", "84.0"), ("CALL", None), ("", None), ("-5", None), ("0", None), ("1.2.3", None), ("nan", None),
])
def test_money(text, value):
    assert money(text) == (D(value) if value else None)


def test_csv_with_semicolons_and_windows_letters():
    assert parse("Artikel;Preis\nK1;89,95\nTür;1\n".encode("cp1252"), "a.csv") == [
        ["Artikel", "Preis"], ["K1", "89,95"], ["Tür", "1"]]


def test_quoted_cells_and_blank_lines():
    assert parse(b'sku,name\n\nA,"Rug, 5x8"\n', "a.csv") == [["sku", "name"], ["A", "Rug, 5x8"]]


def test_tabs_pasted_from_a_spreadsheet():
    assert parse(b"sku\tcost\nA\t1,200.00\n", "pasted") == [["sku", "cost"], ["A", "1,200.00"]]


def test_workbook():
    book = openpyxl.Workbook()
    book.active.append(["sku", "cost"])
    book.active.append(["A", 12.5])
    book.active.append([48213, 100])
    out = io.BytesIO()
    book.save(out)
    assert parse(out.getvalue(), "a.xlsx") == [["sku", "cost"], ["A", "12.5"], ["48213", "100"]]


@pytest.mark.parametrize(("data", "name", "says"), [
    (b"", "a.csv", "empty"),
    (b"PK\x03\x04broken", "a.xlsx", "workbook"),
    (b"\x00\x01\x02" * 50, "a.csv", "not a text"),
    (b"\n".join(b"a,1" for _ in range(6000)), "a.csv", "5,000"),
    (b",".join(b"a" for _ in range(80)), "a.csv", "40 columns"),
    (b"\xd0\xcf\x11\xe0old", "a.xls", "xlsx"),
])
def test_refusals_name_the_reason(data, name, says):
    with pytest.raises(ValueError, match=says):
        parse(data, name)
