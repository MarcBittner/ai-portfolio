"""Reads invoice lines a visitor pastes as CSV. Every refusal names the line and the field."""

import csv
import re
from decimal import Decimal, InvalidOperation

HEADER = ["invoice_no", "vendor", "po_number", "line", "qty", "unit_price"]
MAX_LINES = 200


class PasteError(ValueError):
    def __init__(self, line: int, field: str, message: str):
        super().__init__(f"Line {line}, {field}: {message}")
        self.field = field


def parse(text: str) -> list[tuple]:
    rows = [(n, r) for n, r in enumerate(csv.reader(text.splitlines()), 1) if any(c.strip() for c in r)]
    if not rows or [c.strip().lower() for c in rows[0][1]] != HEADER:
        raise PasteError(1, "header", "the first line must be " + ",".join(HEADER))
    if len(rows) == 1:
        raise PasteError(2, "header", "add at least one invoice line")
    if len(rows) > MAX_LINES + 1:
        raise PasteError(rows[MAX_LINES + 1][0], "rows", f"at most {MAX_LINES} lines")
    out = []
    for n, row in rows[1:]:
        if len(row) != len(HEADER):
            raise PasteError(n, "columns", f"expected {len(HEADER)} values, found {len(row)}")
        values = dict(zip(HEADER, (c.strip() for c in row)))
        for name in ("invoice_no", "vendor", "po_number"):
            if not 0 < len(values[name]) <= 60:
                raise PasteError(n, name, "1 to 60 characters")
        for name in ("line", "qty"):
            if not re.fullmatch(r"[0-9]{1,7}", values[name]) or int(values[name]) == 0:
                raise PasteError(n, name, "a whole number from 1 to 9999999")
        try:
            price = Decimal(values["unit_price"].lstrip("$"))
            ok = price.is_finite() and 0 < price <= 10_000_000 and price == price.quantize(Decimal("0.01"))
        except InvalidOperation:
            ok = False
        if not ok:
            raise PasteError(n, "unit_price", "an amount above 0 with at most two decimals, for example 312.50")
        out.append((values["invoice_no"], values["vendor"], values["po_number"], int(values["line"]),
                    int(values["qty"]), int(price * 100)))
    return out
