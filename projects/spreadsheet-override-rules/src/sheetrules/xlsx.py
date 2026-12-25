"""Read an .xlsx workbook as it is: values, formulas and dates. Nothing is run and nothing is written to disk."""
import io
import re
import zipfile
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from xml.etree import ElementTree

from .formula import col_number, shift

MAX_UNPACKED = 40_000_000
MAX_CELLS = 200_000
NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
REL = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"


@dataclass
class Sheet:
    name: str
    values: dict = field(default_factory=dict)  # (column letters, row) -> value
    formulas: dict = field(default_factory=dict)  # (column letters, row) -> formula without "="

    @property
    def last_row(self):
        return max((r for _, r in self.values), default=0)

    @property
    def columns(self):
        return sorted({c for c, _ in self.values}, key=col_number)


def _xml(book, name):
    data = book.read(name)
    if b"<!DOCTYPE" in data[:2000]:
        raise ValueError("This workbook holds something a normal workbook does not. It was not read.")
    return ElementTree.fromstring(data)


def _date_styles(book):
    if "xl/styles.xml" not in book.namelist():
        return set()
    root = _xml(book, "xl/styles.xml")
    custom = {int(f.get("numFmtId")): f.get("formatCode", "") for f in root.iterfind(".//m:numFmt", NS)}
    out = set()
    for i, xf in enumerate(root.iterfind("m:cellXfs/m:xf", NS)):
        n = int(xf.get("numFmtId") or 0)
        code = re.sub(r'"[^"]*"|\[[^\]]*\]|\\.', "", custom.get(n, "")).lower()
        if 14 <= n <= 17 or n == 22 or "yy" in code or "d" in code and "m" in code:
            out.add(i)
    return out


def _number(text, kind):
    try:
        n = kind(text)
    except ValueError:
        n = None
    if n is None or not abs(n) < float("inf"):
        raise ValueError("The workbook has a number that cannot be read. Open it in Excel and save it again.")
    return n


def _value(cell, shared, dates):
    kind, v = cell.get("t"), cell.findtext("m:v", None, NS)
    if kind == "inlineStr":
        return "".join(t.text or "" for t in cell.iterfind(".//m:t", NS))
    if not v:
        return None
    if kind == "s":
        return shared[_number(v, int)]
    if kind in ("str", "e", "d"):
        return v
    if kind == "b":
        return v == "1"
    n = _number(v, float)
    if _number(cell.get("s") or 0, int) in dates and 1 <= n < 2_958_466:
        return (datetime(1899, 12, 30) + timedelta(days=n)).date().isoformat()
    return int(n) if n.is_integer() else n


def read(data):
    """All sheets of the workbook, in order."""
    try:
        book = zipfile.ZipFile(io.BytesIO(data))
        if sum(i.file_size for i in book.infolist()) > MAX_UNPACKED:
            raise ValueError("The workbook is too large once unpacked. Send only the sheet and its lists.")
        names = set(book.namelist())
        if "xl/workbook.xml" not in names:
            raise ValueError("This is not an .xlsx workbook. Open it in Excel and save it as .xlsx.")
        shared = []
        if "xl/sharedStrings.xml" in names:
            shared = ["".join(t.text or "" for t in si.iterfind(".//m:t", NS))
                      for si in _xml(book, "xl/sharedStrings.xml").iterfind("m:si", NS)]
        dates = _date_styles(book)
        targets = {r.get("Id"): r.get("Target") for r in _xml(book, "xl/_rels/workbook.xml.rels")}
        sheets, count = [], 0
        for s in _xml(book, "xl/workbook.xml").iterfind("m:sheets/m:sheet", NS):
            path = targets.get(s.get(REL), "")
            path = path.lstrip("/") if path.startswith("/") else f"xl/{path}"
            if path not in names or "worksheets" not in path:
                continue
            sheet = Sheet(s.get("name"))
            _fill(sheet, _xml(book, path), shared, dates)
            count += len(sheet.values)
            if count > MAX_CELLS:
                raise ValueError(f"The workbook has more than {MAX_CELLS:,} filled cells. Send a shorter period.")
            sheets.append(sheet)
    except (zipfile.BadZipFile, ElementTree.ParseError, KeyError, IndexError, NotImplementedError, RuntimeError,
            OverflowError):
        raise ValueError("This file cannot be read as an .xlsx workbook. Open it in Excel and save it again.") from None
    if not sheets:
        raise ValueError("The workbook has no sheet with cells.")
    return sheets


def _fill(sheet, root, shared, dates):
    masters = {}
    for cell in root.iterfind("m:sheetData/m:row/m:c", NS):
        m = re.fullmatch(r"([A-Z]{1,3})(\d+)", cell.get("r") or "")
        if not m:
            raise ValueError("The workbook has cells without an address. Save it again in Excel.")
        at = (m[1], int(m[2]))
        value = _value(cell, shared, dates)
        f = cell.find("m:f", NS)
        if f is not None:
            text = (f.text or "").strip()
            if f.get("t") == "shared":
                # Excel stores a copied-down formula once and lets the other cells point to it.
                if text:
                    masters[f.get("si")] = (text, at)
                elif f.get("si") in masters and masters[f.get("si")][1][0] == at[0]:
                    first, home = masters[f.get("si")]
                    text = shift(first, at[1] - home[1])
                else:
                    text = "SHARED_ACROSS()"
            sheet.formulas[at] = text or "UNKNOWN()"
        if value is not None and value != "":
            sheet.values[at] = value
        elif f is not None:
            sheet.values[at] = ""
