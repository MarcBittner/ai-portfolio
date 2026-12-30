"""A visitor's own account list. Read, ranked and thrown away."""

from __future__ import annotations

import csv
import io
import math

from .data import STAGES

COLUMNS = ["account", "seats", "stage", "amount", "last_touch_days", "next_step", "close_in_days", "partner"]
SAMPLE = """account,seats,stage,amount,last_touch_days,next_step,close_in_days,partner
North Mill Co,80,Proposal,3400,6,Quote sent,30,
Harbour Vets,25,Negotiation,950,41,,-3,Copperline IT
Ashby Freight,210,Prospect,0,0,,,
Lumen Studio,40,Discovery done,1500,12,Demo booked,55,
"""


def _number(row: dict, col: str, line: int, low: float, high: float, blank: float | None) -> float | None:
    text = (row.get(col) or "").strip()
    if not text:
        if blank is None and col != "close_in_days":
            raise ValueError(f"line {line}, column {col}: a number is needed")
        return blank
    try:
        n = float(text)
    except ValueError:
        raise ValueError(f"line {line}, column {col}: '{text[:30]}' is not a number") from None
    if not math.isfinite(n) or not low <= n <= high:
        raise ValueError(f"line {line}, column {col}: must be from {low:,.0f} to {high:,.0f}")
    return n


def read(text: str) -> list[dict]:
    reader = csv.DictReader(io.StringIO(text.strip()))
    try:
        missing = [c for c in COLUMNS if c not in (reader.fieldnames or [])]
        if missing:
            raise ValueError(f"the first line lacks the column {missing[0]}; it must be {','.join(COLUMNS)}")
        rows = list(reader)
    except csv.Error as e:
        raise ValueError(f"not readable as CSV: {e}") from None
    if not rows:
        raise ValueError("add at least one account under the first line")
    if len(rows) > 500:
        raise ValueError("at most 500 accounts")
    out = []
    for i, row in enumerate(rows):
        line = i + 2
        name = (row.get("account") or "").strip()[:60]
        if not name:
            raise ValueError(f"line {line}, column account: a name is needed")
        stage = next((s for s in STAGES if s.lower() == (row.get("stage") or "").strip().lower()), None)
        if not stage:
            raise ValueError(f"line {line}, column stage: use one of {', '.join(STAGES)}")
        close = _number(row, "close_in_days", line, -3650, 3650, None)
        out.append({
            "id": f"u{i}", "account": name, "seats": int(_number(row, "seats", line, 1, 100_000, None)), "stage": stage,
            "amount": _number(row, "amount", line, 0, 10_000_000, 0.0),
            "last_touch_days": int(_number(row, "last_touch_days", line, 0, 3650, 0.0)),
            "next_step": (row.get("next_step") or "").strip()[:60], "close_in_days": None if close is None else int(close),
            "partner": (row.get("partner") or "").strip()[:60], "signal": "", "owned": [],
        })
    return out
