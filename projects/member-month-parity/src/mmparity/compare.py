"""Cell by cell comparison of the two summaries, and of two CSV files a visitor pastes."""
import csv
import io
from dataclasses import replace
from decimal import Decimal, InvalidOperation

from .data import sample
from .jobs import Fixes, distributed, single_machine

FIELDS = ("member_months", "claims", "paid")
CAUSES = {
    "order": "Two versions of a claim arrived the same day",
    "money": "Money was read as a 32-bit float",
    "spans": "A member's spans landed on different partitions",
    "blank": "Rows with a blank plan code",
}


def _value(cell, field):
    if cell is None:
        return None
    return round(cell[field]) if field == "paid" else cell[field]


def diff(old, new, accept_blank=False):
    out = []
    for key in sorted(set(old) | set(new)):
        a, b = old.get(key), new.get(key)
        changed = [f for f in FIELDS if _value(a, f) != _value(b, f)]
        if changed:
            accepted = accept_blank and a is None and not key[1]
            out.append({"month": key[0], "plan": key[1], "changed": changed, "accepted": accepted,
                        "old": {f: _value(a, f) for f in FIELDS}, "new": {f: _value(b, f) for f in FIELDS}})
    return out


def run(partitions, fixes, accept_blank=False):
    spans, claims = sample()
    old = single_machine(spans, claims)
    new = distributed(spans, claims, partitions, fixes)
    cells = diff(old, new, accept_blank)
    open_cells = [c for c in cells if not c["accepted"]]
    causes = []
    for name, title in CAUSES.items():
        if getattr(fixes, name):
            continue
        # A cause is what stays different when every other cause is repaired.
        only = replace(Fixes(True, True, True, True), **{name: False})
        hit = len(diff(old, distributed(spans, claims, partitions, only), accept_blank and name == "blank"))
        if name == "blank" and accept_blank:
            hit = 0
        if hit:
            causes.append({"id": name, "title": title, "cells": hit})
    verdict = "differs" if open_cells else "same_except_accepted" if cells else "same"
    return {"verdict": verdict, "compared": len(set(old) | set(new)), "open": len(open_cells),
            "accepted": len(cells) - len(open_cells), "cells": cells, "causes": causes,
            "rows_in": {"eligibility_spans": len(spans), "claim_lines": len(claims)}}


def detail(partitions, fixes, month, plan):
    spans, claims = sample()
    a = single_machine(spans, claims).get((month, plan))
    b = distributed(spans, claims, partitions, fixes).get((month, plan))
    if a is None and b is None:
        raise KeyError("no such month and plan")
    empty = {"members": set(), "lines": {}, "member_months": 0}
    a, b = a or empty, b or empty
    lines = [{"claim": c, "old": a["lines"].get(c), "new": b["lines"].get(c)}
             for c in sorted(set(a["lines"]) | set(b["lines"])) if a["lines"].get(c) != b["lines"].get(c)]
    extra = b["member_months"] - len(b["members"])
    return {"claims": lines[:20], "claims_total": len(lines),
            "members_only_old": sorted(a["members"] - b["members"])[:20],
            "members_only_new": sorted(b["members"] - a["members"])[:20],
            "counted_twice": max(extra, 0)}


class BadInput(ValueError):
    def __init__(self, field, message):
        super().__init__(message)
        self.field = field


def _read(text, field, keys):
    if len(text) > 200_000:
        raise BadInput(field, "The file is over 200,000 characters. Paste a smaller part.")
    rows = [r for r in csv.reader(io.StringIO(text.strip())) if r]
    if len(rows) < 2:
        raise BadInput(field, "Paste a header line and at least one row.")
    header = [h.strip() for h in rows[0]]
    if len(set(header)) != len(header):
        raise BadInput(field, "Two columns have the same name.")
    if len(header) <= keys:
        raise BadInput(field, f"Needs more than {keys} columns: the key columns and something to compare.")
    out = {}
    for n, row in enumerate(rows[1:], 2):
        if len(row) != len(header):
            raise BadInput(field, f"Line {n} has {len(row)} values, the header has {len(header)}.")
        key = tuple(v.strip() for v in row[:keys])
        if key in out:
            raise BadInput(field, f"Line {n} repeats the key {', '.join(key)}. Use more key columns.")
        out[key] = dict(zip(header[keys:], (v.strip() for v in row[keys:])))
    return header, out


def _same(a, b):
    if a == b:
        return True
    try:
        return Decimal(a) == Decimal(b)
    except InvalidOperation:
        return False


def compare_files(old_text, new_text, keys):
    header_a, a = _read(old_text, "old", keys)
    header_b, b = _read(new_text, "new", keys)
    if sorted(header_a) != sorted(header_b) or header_a[:keys] != header_b[:keys]:
        only = sorted(set(header_a) ^ set(header_b))
        raise BadInput("new", "The columns differ from the old file" + (f": {', '.join(only)}" if only else
                                                                        " in the order of the key columns") + ".")
    changed = [{"key": list(k), "column": col, "old": a[k][col], "new": b[k][col]}
               for k in a if k in b for col in a[k] if not _same(a[k][col], b[k][col])]
    missing = [list(k) for k in a if k not in b]
    extra = [list(k) for k in b if k not in a]
    return {"same": not (changed or missing or extra), "rows_old": len(a), "rows_new": len(b),
            "changed": changed[:50], "missing": missing[:50], "extra": extra[:50],
            "totals": {"changed": len(changed), "missing": len(missing), "extra": len(extra)}}
