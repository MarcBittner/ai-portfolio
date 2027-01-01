"""Reads a purchase order PDF: words with positions, table rows rebuilt across pages.

Every value keeps its text as printed, its page and its box (fractions of the page). A value that
is not on the page stays empty. Pages with no text layer are read with tesseract if it is installed.
"""

import datetime as dt
import functools
import io
import os
import re
import shutil
import subprocess
import threading
from decimal import Decimal, InvalidOperation

import pdfplumber
import pypdfium2 as pdfium

from . import model
from .data import CUSTOMERS

# pdfium must not be used from two threads at once.
PDFIUM_LOCK = threading.Lock()
OCR_DPI = 300
SURE = 60

# column -> headings that name it, as word tuples
HEADINGS = {
    "no": [("line",), ("pos",)],
    "item": [("item", "no."), ("our", "part", "#"), ("catalog", "no"), ("article",)],
    "desc": [("item", "description"), ("description",), ("text",)],
    "qty": [("qty",), ("quantity",)],
    "unit": [("unit",), ("uom",)],
    "price": [("unit", "price"), ("each", "price"), ("net", "price"), ("price",)],
    "amount": [("line", "total"), ("net", "value"), ("amount",), ("ext.",)],
}
PO_LABELS = [("po", "number:"), ("po", "no."), ("order", "no.")]
DATE_LABELS = [("order", "date:"), ("date:",)]
TOTAL_LABELS = [("order", "total:"), ("po", "total"), ("total",)]
DATE_FORMATS = ("%Y-%m-%d", "%m/%d/%Y", "%b %d, %Y", "%d-%b-%Y")


def render_png(pdf: bytes, page: int, dpi: int = 100) -> bytes:
    with PDFIUM_LOCK:
        document = pdfium.PdfDocument(pdf)
        try:
            image = document[page - 1].render(scale=dpi / 72, grayscale=True).to_pil()
        finally:
            document.close()
    out = io.BytesIO()
    image.save(out, "PNG", optimize=True)
    return out.getvalue()


def page_count(pdf: bytes) -> int:
    with PDFIUM_LOCK:
        document = pdfium.PdfDocument(pdf)
        try:
            return len(document)
        finally:
            document.close()


def _ocr(pdf: bytes, page: int) -> list[dict]:
    png = render_png(pdf, page, OCR_DPI)
    done = subprocess.run(
        ["tesseract", "stdin", "stdout", "--psm", "4", "-l", "eng", "tsv"],
        input=png, capture_output=True, timeout=60, check=True, env={**os.environ, "OMP_THREAD_LIMIT": "1"},
    )
    scale = 72 / OCR_DPI
    words = []
    for row in done.stdout.decode("utf-8", "replace").splitlines()[1:]:
        parts = row.split("\t")
        if len(parts) != 12 or parts[0] != "5" or not parts[11].strip():
            continue
        left, top, width, height = (int(parts[i]) * scale for i in (6, 7, 8, 9))
        words.append({"text": parts[11].strip(), "x0": left, "x1": left + width, "top": top,
                      "bottom": top + height, "sure": float(parts[10]) >= SURE})
    return words


def _pages(pdf: bytes) -> tuple[str, list[tuple[float, float, list[dict]]]]:
    """(source, [(width, height, words)]) with source text, ocr or none."""
    with pdfplumber.open(io.BytesIO(pdf)) as document:
        pages = [(float(p.width), float(p.height),
                  [{**w, "sure": True} for w in p.extract_words(x_tolerance=1.5)]) for p in document.pages]
    if any(words for _, _, words in pages):
        return "text", pages
    if not shutil.which("tesseract"):
        return "none", pages
    return "ocr", [(w, h, _ocr(pdf, n)) for n, (w, h, _) in enumerate(pages, start=1)]


def _rows(words: list[dict]) -> list[list[dict]]:
    rows: list[list[dict]] = []
    middle = 0.0
    for word in sorted(words, key=lambda w: (w["top"] + w["bottom"]) / 2):
        here = (word["top"] + word["bottom"]) / 2
        if rows and here - middle <= 5:
            rows[-1].append(word)
        else:
            rows.append([word])
            middle = here
    return [sorted(row, key=lambda w: w["x0"]) for row in rows]


def _value(words: list[dict], page: int, width: float, height: float, text: str | None = None) -> dict:
    return {
        "text": text if text is not None else " ".join(w["text"] for w in words),
        "page": page,
        "box": [round(min(w["x0"] for w in words) / width, 4), round(min(w["top"] for w in words) / height, 4),
                round(max(w["x1"] for w in words) / width, 4), round(max(w["bottom"] for w in words) / height, 4)],
        "sure": all(w["sure"] for w in words),
    }


def _find(row: list[dict], label: tuple) -> int | None:
    low = [w["text"].lower() for w in row]
    for i in range(len(low) - len(label) + 1):
        if tuple(low[i:i + len(label)]) == label:
            return i
    return None


def _header(row: list[dict]) -> list[dict] | None:
    """The columns of a table heading row, or None if the row is not one."""
    phrases = sorted(((p, name) for name, all_ in HEADINGS.items() for p in all_), key=lambda x: -len(x[0]))
    low = [w["text"].lower() for w in row]
    columns, i = [], 0
    while i < len(row):
        for phrase, name in phrases:
            if tuple(low[i:i + len(phrase)]) == phrase:
                columns.append({"name": name, "x0": row[i]["x0"], "x1": row[i + len(phrase) - 1]["x1"]})
                i += len(phrase)
                break
        else:
            i += 1
    return columns if {"item", "qty", "price"} <= {c["name"] for c in columns} else None


def _cells(row: list[dict], columns: list[dict]) -> dict[str, list[dict]]:
    cells: dict[str, list[dict]] = {}
    for word in row:
        overlaps = [(min(word["x1"], c["x1"]) - max(word["x0"], c["x0"]), c["name"]) for c in columns]
        best, name = max(overlaps)
        if best <= 0:
            left = [c for c in columns if c["x0"] <= word["x0"] + 2]
            name = (max(left, key=lambda c: c["x0"]) if left else columns[0])["name"]
        cells.setdefault(name, []).append(word)
    return cells


def number(text: str) -> Decimal | None:
    if not re.fullmatch(r"\d{1,3}(,\d{3})*(\.\d+)?|\d+(\.\d+)?", text):
        return None
    try:
        return Decimal(text.replace(",", ""))
    except InvalidOperation:
        return None


def _date(text: str) -> str | None:
    for pattern in DATE_FORMATS:
        try:
            return dt.datetime.strptime(text, pattern).date().isoformat()
        except ValueError:
            continue
    return None


def _labelled(row, labels, page, width, height) -> dict | None:
    for label in labels:
        at = _find(row, label)
        if at is not None and len(row) > at + len(label):
            return _value(row[at + len(label):at + len(label) + 1], page, width, height)
    return None


def _date_value(row, page, width, height) -> dict | None:
    for label in DATE_LABELS:
        at = _find(row, label)
        if at is None:
            continue
        for length in (1, 3):
            words = row[at + len(label):at + len(label) + length]
            value = _value(words, page, width, height) if len(words) == length else None
            if value and _date(value["text"]):
                return {**value, "iso": _date(value["text"])}
    return None


def _empty(source: str, pages: int) -> dict:
    return {"source": source, "read_by": "rules", "pages": pages, "problem": None, "po": None, "date": None,
            "customer": None, "revision": 1, "revision_at": None, "total": None, "lines": []}


def parse(source: str, pages: list) -> dict:
    doc = _empty(source, len(pages))
    for page, (width, height, words) in enumerate(pages, start=1):
        columns = None
        for row in _rows(words):
            joined = " ".join(w["text"] for w in row)
            if not doc["customer"]:
                for code, name in CUSTOMERS.items():
                    at = _find(row, tuple(name.lower().split()))
                    if at is not None:
                        found = _value(row[at:at + len(name.split())], page, width, height)
                        doc["customer"] = {**found, "code": code}
            header = _header(row)
            if header:  # the heading again on a later page is a heading, not an item
                columns = header
                continue
            po = _labelled(row, PO_LABELS, page, width, height)
            if po and re.search(r"\d", po["text"]):  # "(continued)" after the label is not a number
                doc["po"] = doc["po"] or po
            doc["date"] = doc["date"] or _date_value(row, page, width, height)
            revision = _labelled(row, [("revision:",)], page, width, height)
            if revision and revision["text"].isdigit():
                doc["revision"], doc["revision_at"] = int(revision["text"]), revision
            total = _labelled(row, TOTAL_LABELS, page, width, height)
            if total and number(total["text"]) is not None and "line total" not in joined.lower():
                doc["total"] = total
                columns = None
                continue
            if not columns:
                continue
            cells = _cells(row, columns)
            numeric = [k for k in ("qty", "price") if k in cells and number(cells[k][0]["text"]) is not None]
            if "item" in cells and numeric:
                line = {k: _value(cells[k], page, width, height) if k in cells else None
                        for k in ("item", "desc", "qty", "unit", "price", "amount")}
                doc["lines"].append(line)
    if not doc["lines"]:
        doc["problem"] = "layout"
    return doc


@functools.lru_cache(maxsize=64)
def _read_cached(pdf: bytes, gateway: str) -> dict:
    source, pages = _pages(pdf)
    if source == "none":
        return {**_empty(source, len(pages)), "problem": "no_text"}
    doc = parse(source, pages)
    if doc["problem"] == "layout" and gateway:
        doc = model.read_unknown_layout(doc, pages, _value)
    return doc


def read(pdf: bytes) -> dict:
    gateway = os.environ.get("LLM_GATEWAY_URL", "")
    # A scan read while tesseract is missing must not be served from the cache later.
    if not shutil.which("tesseract"):
        return _read_cached.__wrapped__(pdf, gateway)
    return _read_cached(pdf, gateway)
