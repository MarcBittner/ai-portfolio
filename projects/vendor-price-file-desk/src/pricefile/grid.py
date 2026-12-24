"""Turns an uploaded or pasted price file into rows of text, and text into money."""

import csv
import io
import re
import zipfile
from decimal import Decimal

import openpyxl

MAX_BYTES = 3_000_000
MAX_UNPACKED = 40_000_000
MAX_ROWS = 5_000
MAX_COLUMNS = 40
MAX_CELL = 200

Grid = list[list[str]]


def money(text: str) -> Decimal | None:
    """A positive amount, or None. Reads 1,249.50 and 1.249,50 alike; a lone comma before two digits is a decimal."""
    t = re.sub(r"(?i)usd|eur|gbp|[$€£\s\u00a0]", "", text)
    if not re.fullmatch(r"[\d.,]{1,15}", t):
        return None
    if "," in t and "." in t:
        decimal_mark = max(",", ".", key=t.rfind)
        t = t.replace("," if decimal_mark == "." else ".", "").replace(",", ".")
    elif re.fullmatch(r"\d+,\d{1,2}", t):
        t = t.replace(",", ".")
    else:
        t = t.replace(",", "")
    if not re.fullmatch(r"\d+(\.\d*)?|\.\d+", t):
        return None
    value = Decimal(t)
    return value if value > 0 else None


def _cell(value: object) -> str:
    if value is None:
        return ""
    if isinstance(value, float):
        return str(int(value)) if value.is_integer() else repr(round(value, 6))
    return " ".join(str(value).split())[:MAX_CELL]


def _workbook(data: bytes) -> Grid:
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            if sum(i.file_size for i in z.infolist()) > MAX_UNPACKED:
                raise ValueError("This workbook unpacks to more than 40 MB. Save the price sheet on its own.")
        book = openpyxl.load_workbook(io.BytesIO(data), read_only=True, data_only=True)
        sheet = book.worksheets[0]
        # Some exporters declare the wrong sheet size, and read-only mode would believe it.
        sheet.reset_dimensions()
        rows: Grid = []
        for cells in sheet.iter_rows(values_only=True, max_row=MAX_ROWS * 2):
            rows.append([_cell(v) for v in cells[: MAX_COLUMNS * 5]])
        return rows
    except ValueError:
        raise
    except Exception as e:  # openpyxl raises many types for a damaged file
        raise ValueError("This workbook cannot be opened. Save it again as .xlsx or .csv.") from e


def _text(data: bytes) -> Grid:
    if b"\0" in data[:2000] and not data.startswith((b"\xff\xfe", b"\xfe\xff")):
        raise ValueError("This is not a text or .xlsx file.")
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        text = data.decode("utf-16", "replace")
    else:
        try:
            text = data.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = data.decode("cp1252", "replace")
    head = "\n".join(text.splitlines()[:30])
    mark = max("\t;,|", key=head.count)
    if mark == "," and head.count(";") >= max(1, len(head.splitlines()) - 1):
        mark = ";"
    try:
        return [[_cell(c) for c in row] for row in csv.reader(io.StringIO(text, newline=""), delimiter=mark)]
    except csv.Error as e:
        raise ValueError(f"This file cannot be split into columns: {e}.") from e


def clean(rows: Grid) -> Grid:
    """Drops blank rows and trailing blank cells, and applies the size limits."""
    rows = [r for r in rows if any(c.strip() for c in r)]
    if not rows:
        raise ValueError("The file is empty.")
    if len(rows) > MAX_ROWS:
        raise ValueError(f"The file has more than {MAX_ROWS:,} rows. Split it by collection.")
    width = max(max(i for i, c in enumerate(r) if c.strip()) + 1 for r in rows)
    if width > MAX_COLUMNS:
        raise ValueError(f"The file has more than {MAX_COLUMNS} columns. Remove the ones that are not prices.")
    return [[c.strip()[:MAX_CELL] for c in (r + [""] * width)[:width]] for r in rows]


def parse(data: bytes, name: str) -> Grid:
    if not data.strip():
        raise ValueError("The file is empty.")
    if len(data) > MAX_BYTES:
        raise ValueError("The file is larger than 3 MB.")
    if data.startswith(b"\xd0\xcf\x11\xe0"):
        raise ValueError("This is an old .xls workbook. Save it as .xlsx or .csv.")
    return clean(_workbook(data) if data.startswith(b"PK") else _text(data))
