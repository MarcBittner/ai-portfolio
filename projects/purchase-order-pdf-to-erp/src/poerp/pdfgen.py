"""Writes purchase order PDFs in six layouts, one of them as a scanned picture.

The same order always gives the same bytes, so a mail sent again has the same file hash.
"""

import datetime as dt
import functools
import io
import json
import threading
from decimal import Decimal

import pypdfium2 as pdfium
from PIL import Image
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas

from .data import CATALOG, CUSTOMERS, XREF

WIDTH, HEIGHT = 612, 792
# pdfium must not be used from two threads at once.
PDFIUM_LOCK = threading.Lock()

# layout: columns as (field, heading, x, alignment). A right-aligned column ends at x.
COLUMNS = {
    "A": [("no", "Line", 40, "l"), ("item", "Item no.", 75, "l"), ("desc", "Description", 160, "l"),
          ("qty", "Qty", 385, "r"), ("unit", "Unit", 402, "l"), ("price", "Unit price", 490, "r"),
          ("amount", "Amount", 570, "r")],
    "B": [("item", "Our part #", 40, "l"), ("desc", "Description", 130, "l"), ("unit", "UOM", 340, "l"),
          ("qty", "Quantity", 430, "r"), ("price", "Price", 495, "r"), ("amount", "Ext.", 570, "r")],
    "C": [("qty", "Qty", 62, "r"), ("unit", "UOM", 80, "l"), ("item", "Catalog no", 125, "l"),
          ("desc", "Item description", 220, "l"), ("price", "Each price", 480, "r"),
          ("amount", "Line total", 570, "r")],
    "E": [("no", "Pos", 40, "l"), ("item", "Article", 75, "l"), ("desc", "Text", 165, "l"),
          ("qty", "Quantity", 390, "r"), ("unit", "UoM", 405, "l"), ("price", "Net price", 495, "r"),
          ("amount", "Net value", 570, "r")],
}
LABELS = {
    "A": ("PURCHASE ORDER", "PO number:", "Order date:", "Order total:"),
    "B": ("Purchase Order", "PO No.", "Date:", "PO total"),
    "C": ("PURCHASE ORDER", "Order no.", "Date:", "Total"),
    "E": ("Purchase order", "PO number:", "Date:", "Order total:"),
}


def _date(layout: str, day: str) -> str:
    d = dt.date.fromisoformat(day)
    return {"B": d.strftime("%m/%d/%Y"), "C": d.strftime("%b %d, %Y"), "E": d.strftime("%d-%b-%Y")}.get(layout, day)


def money(value: Decimal) -> str:
    return f"{value:,.2f}"


def _description(customer: str, item: str) -> str:
    sku = XREF.get(customer, {}).get(item, item)
    return CATALOG[sku][0] if sku in CATALOG else "Special order item"


def rows_of(order: dict) -> list[dict]:
    """The printed cells of each line. `amounts` overrides a line amount to plant a wrong one."""
    wrong = order.get("amounts", {})
    rows = []
    for index, (item, qty, unit, price) in enumerate(order["lines"]):
        amount = Decimal(str(wrong.get(index, Decimal(price) * qty)))
        rows.append({"no": str(index + 1), "item": item, "desc": _description(order["customer"], item),
                     "qty": str(qty), "unit": unit, "price": money(Decimal(price)), "amount": money(amount),
                     "value": amount})
    return rows


def printed_total(order: dict) -> Decimal:
    if "total" in order:
        return Decimal(order["total"])
    return sum((row["value"] for row in rows_of(order)), Decimal(0))


def _text(c, x: float, y: float, text: str, size: float = 9, bold: bool = False, align: str = "l") -> None:
    c.setFont("Helvetica-Bold" if bold else "Helvetica", size)
    (c.drawRightString if align == "r" else c.drawString)(x, HEIGHT - y, text)


def _letter(c, order: dict) -> None:
    """A layout with no table: the order is written as sentences."""
    _text(c, 60, 70, CUSTOMERS[order["customer"]], 14, True)
    _text(c, 60, 110, f"Dear team, this is our order {order['po']} of {order['date']}.")
    y = 140
    for item, qty, unit, price in order["lines"]:
        word = "boxes" if unit == "BX" else "pieces"
        _text(c, 60, y, f"Please send {qty} {word} of {item} at {money(Decimal(price))} per {unit}.")
        y += 18
    _text(c, 60, y + 14, f"Together this comes to {money(printed_total(order))}.")
    _text(c, 60, y + 44, "Kind regards, Materials Management")


def _table(c, order: dict) -> None:
    layout = order["layout"]
    columns = COLUMNS[layout]
    title, po_label, date_label, total_label = LABELS[layout]
    rows = rows_of(order)
    per_page = order.get("rows_per_page", 30)
    pages = [rows[i:i + per_page] for i in range(0, len(rows), per_page)] or [[]]
    for number, page in enumerate(pages, start=1):
        _text(c, 40, 56, CUSTOMERS[order["customer"]], 14, True)
        _text(c, 570, 56, title, 12, True, "r")
        if number == 1:
            if order["po"]:
                _text(c, 40, 92, f"{po_label} {order['po']}")
            _text(c, 40, 107, f"{date_label} {_date(layout, order['date'])}")
            if order.get("revision"):
                _text(c, 40, 122, f"Revision: {order['revision']}")
            _text(c, 370, 92, "Ship to: Central receiving, Dock 2")
            _text(c, 370, 107, "Payment: net 30 days")
        else:
            _text(c, 40, 92, f"{po_label} {order['po']} (continued)" if order["po"] else "(continued)")
        y = 160
        for _, heading, x, align in columns:
            _text(c, x, y, heading, 9, True, align)
        c.line(40, HEIGHT - y - 5, 572, HEIGHT - y - 5)
        for row in page:
            y += 22
            for field, _, x, align in columns:
                _text(c, x, y, row[field], 9, False, align)
        if number == len(pages):
            c.line(360, HEIGHT - y - 10, 572, HEIGHT - y - 10)
            _text(c, 470, y + 28, total_label, 10, True, "r")
            _text(c, 570, y + 28, money(printed_total(order)), 10, True, "r")
        _text(c, 570, 760, f"Page {number} of {len(pages)}", 8, False, "r")
        if number < len(pages):
            c.showPage()


def _write(order: dict) -> bytes:
    buffer = io.BytesIO()
    c = canvas.Canvas(buffer, pagesize=(WIDTH, HEIGHT), invariant=1)
    (_letter if order["layout"] == "F" else _table)(c, order)
    c.save()
    return buffer.getvalue()


def _scan(data: bytes) -> bytes:
    """Turn every page into a slightly tilted gray picture, which has no text layer."""
    with PDFIUM_LOCK:
        source = pdfium.PdfDocument(data)
        images = [page.render(scale=200 / 72, grayscale=True).to_pil().convert("L") for page in source]
        source.close()
    buffer = io.BytesIO()
    c = canvas.Canvas(buffer, pagesize=(WIDTH, HEIGHT), invariant=1)
    for image in images:
        image = image.rotate(0.15, resample=Image.Resampling.BICUBIC, fillcolor=255).point(lambda v: 30 + v * 215 // 255)
        jpeg = io.BytesIO()
        image.save(jpeg, "JPEG", quality=75)
        jpeg.seek(0)
        c.drawImage(ImageReader(jpeg), 0, 0, WIDTH, HEIGHT)
        c.showPage()
    c.save()
    return buffer.getvalue()


@functools.lru_cache(maxsize=32)
def _made(spec: str) -> bytes:
    order = json.loads(spec)
    order["amounts"] = {int(k): v for k, v in order.get("amounts", {}).items()}
    data = _write(order)
    return _scan(data) if order.get("scanned") else data


def make_pdf(order: dict) -> bytes:
    # JSON turns the integer keys of `amounts` into text, so they are turned back.
    return _made(json.dumps(order, sort_keys=True))
