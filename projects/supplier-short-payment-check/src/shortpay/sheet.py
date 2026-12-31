"""Reads the warehouse spreadsheet as people really keep it."""

from dataclasses import dataclass
from datetime import date, datetime
from functools import lru_cache
from pathlib import Path

from openpyxl import load_workbook

from .text import norm_part

PATH = Path(__file__).parent / "data" / "receiving.xlsx"
HEADER = ("po", "part no.", "qty in", "date in")


@dataclass(frozen=True)
class Row:
    row: int
    po: str
    part: str
    part_typed: str
    qty: int
    date: str
    date_was_text: bool
    po_merged: bool
    note: str

    def line(self, ordered_as):
        """ordered_as: the part number as the order system writes it."""
        hints = []
        if self.po_merged:
            hints.append("PO number from a merged cell")
        if self.date_was_text:
            hints.append("date typed as text")
        if self.part_typed != ordered_as:
            hints.append("part number typed differently")
        tail = f" [{', '.join(hints)}]" if hints else ""
        note = f' note: "{self.note}"' if self.note else ""
        return f"row {self.row}: PO {self.po}, {self.part_typed}, {self.qty} in on {self.date}{note}{tail}"


def _date(value):
    if isinstance(value, (datetime, date)):
        return value.strftime("%-d %b %Y"), False
    text = str(value or "").strip()
    for pattern in ("%m/%d/%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(text, pattern).strftime("%-d %b %Y"), True
        except ValueError:
            continue
    return text or "no date", True


@lru_cache(maxsize=1)
def read_sheet(path=PATH):
    ws = load_workbook(path, data_only=True).active
    merged = {}
    for area in ws.merged_cells.ranges:
        value = ws.cell(area.min_row, area.min_col).value
        for r in range(area.min_row, area.max_row + 1):
            for c in range(area.min_col, area.max_col + 1):
                merged[(r, c)] = value
    rows, header_seen = [], False
    for cells in ws.iter_rows():
        number = cells[0].row
        values = [merged.get((number, c.column), c.value) for c in cells]
        if not header_seen:
            header_seen = tuple(str(v or "").strip().lower() for v in values[:4]) == HEADER
            continue
        po, part, qty, day, note = (values + [None] * 5)[:5]
        if po is None or part is None or qty is None:
            continue
        shown, was_text = _date(day)
        rows.append(Row(number, str(po).strip(), norm_part(part), str(part), int(float(str(qty).strip())),
                        shown, was_text, (number, 1) in merged, str(note or "")))
    if not header_seen:
        raise ValueError(f"no header row {HEADER} in {path}")
    return tuple(rows)
