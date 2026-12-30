"""Every figure of the report is computed here, from the order rows."""

import csv
import datetime as dt
import io
import math
import re
import statistics

MAX_ROWS = 5000
WINDOWS = (30, 60, 90, 120)


class BadInput(ValueError):
    pass


def parse(text: str) -> list[tuple[str, dt.date, float, str]]:
    reader = csv.DictReader(io.StringIO(text.strip()))
    need = ("customer", "date", "amount", "channel")
    missing = [n for n in need if n not in (reader.fieldnames or [])]
    if missing:
        raise BadInput(f"orders: missing column {', '.join(missing)}; the first line must be {','.join(need)}")
    rows = []
    for number, row in enumerate(reader, start=2):
        if len(rows) == MAX_ROWS:
            raise BadInput(f"orders: more than {MAX_ROWS} rows")
        try:
            day = dt.date.fromisoformat((row["date"] or "").strip())
        except ValueError:
            raise BadInput(f"orders line {number}: date must be YYYY-MM-DD") from None
        try:
            amount = float(row["amount"])
        except (TypeError, ValueError):
            raise BadInput(f"orders line {number}: amount must be a number") from None
        if not math.isfinite(amount) or not 0 <= amount <= 1e9:
            raise BadInput(f"orders line {number}: amount must be from 0 to 1000000000")
        customer = (row["customer"] or "").strip()
        channel = re.sub(r"[^a-z0-9_]+", "_", (row["channel"] or "").strip().lower())[:24]
        if not customer or not channel:
            raise BadInput(f"orders line {number}: customer and channel must not be empty")
        rows.append((customer, day, amount, channel))
    if not rows:
        raise BadInput("orders: no rows")
    return rows


def _figure(ident: str, label: str, value: float, unit: str) -> dict:
    shown = {"%": f"{value:.1f}%", "$": f"${value:,.0f}", "": f"{value:,.0f}", "days": f"{value:g} days"}[unit]
    return {"id": ident, "label": label, "value": value, "unit": unit, "shown": shown}


def compute(rows: list[tuple[str, dt.date, float, str]], window: int = 90) -> list[dict]:
    """A buyer counts only when the data runs at least `window` days past the first order."""
    if window not in WINDOWS:
        raise BadInput(f"window: must be one of {', '.join(map(str, WINDOWS))}")
    orders: dict[str, list] = {}
    for customer, day, amount, channel in sorted(rows, key=lambda r: r[1]):
        orders.setdefault(customer, []).append((day, amount, channel))
    end = max(r[1] for r in rows)
    holiday, other = [], []
    for history in orders.values():
        first, _, channel = history[0]
        if (end - first).days < window:
            continue
        again = next(((d, a) for d, a, _ in history[1:] if 0 < (d - first).days <= window), None)
        buyer = (channel, None if again is None else (again[0] - first).days, again[1] if again else 0)
        (holiday if first.month in (11, 12) else other).append(buyer)
    if not holiday:
        raise BadInput(f"orders: no first order in November or December with {window} days of data after it")

    def rate(buyers):
        return round(100 * sum(1 for b in buyers if b[1] is not None) / len(buyers), 1)

    back = [b for b in holiday if b[1] is not None]
    out = [
        _figure("window_days", "Days allowed for the second order", window, "days"),
        _figure("holiday_buyers", "New buyers, November and December", len(holiday), ""),
        _figure("holiday_second", "Of those, ordered again", len(back), ""),
        _figure("holiday_rate", "Holiday buyers who ordered again", rate(holiday), "%"),
        _figure("second_revenue", "Money from those second orders", round(sum(b[2] for b in back)), "$"),
    ]
    if back:
        out.append(_figure("median_days", "Median days to the second order",
                           statistics.median(b[1] for b in back), "days"))
    if other:
        out.append(_figure("other_rate", "Buyers of other months who ordered again", rate(other), "%"))
    for channel in sorted({b[0] for b in holiday})[:8]:
        group = [b for b in holiday if b[0] == channel]
        out.append(_figure(f"rate_{channel}", f"Holiday buyers from {channel} who ordered again", rate(group), "%"))
    return out
