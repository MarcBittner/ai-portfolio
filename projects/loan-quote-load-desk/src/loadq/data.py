"""Invented source files. Batch 1 is yesterday's clean load; batch 2 arrives with the usual troubles."""

from datetime import datetime, timedelta

NOW = datetime(2026, 3, 3, 7, 0)
DAY1 = datetime(2026, 3, 1, 8, 0)
DAY2 = datetime(2026, 3, 2, 8, 0)
BANDS = ["A 740+", "B 670-739", "C 580-669"]
STATES = ["NC", "OH", "TX", "AZ"]
LENDERS = ["Northfield Bank", "Harbor Credit Union", "Cedar Lending"]
SOURCES = {"application events": "stream", "lender offers": "batch file", "insurance quotes": "batch file"}


def _t(base: datetime, minutes: int) -> datetime:
    return base + timedelta(minutes=minutes)


def _day(start: int, count: int, base: datetime) -> dict:
    events, offers, quotes = [], [], []
    for n in range(start, start + count):
        app, borrower = f"APP-{n:04d}", f"BR-{n:03d}"
        amount = 5000 + (n * 1700) % 30000
        events.append((f"EV-{n:04d}-S", app, borrower, "submitted", _t(base, n % 50 * 7), amount))
        if n % 5:
            for k in range(1 + n % 3):
                apr = 6.5 + BANDS.index(BANDS[n % 3]) * 4 + k * 0.75 + n % 4 * 0.2
                offers.append((f"OF-{n:04d}-{k}", app, LENDERS[(n + k) % 3], round(apr, 2), _t(base, n % 50 * 7 + 20 + k)))
            if n % 7 in (1, 3, 4):
                events.append((f"EV-{n:04d}-F", app, borrower, "funded", _t(base, n % 50 * 7 + 300), amount))
        if n % 2 == 0:
            quotes.append((f"Q-{n:04d}", borrower, 80 + n * 3 % 90, n % 4 == 0, _t(base, n % 50 * 7 + 60)))
    return {"events": events, "offers": offers, "quotes": quotes}


def batch_one() -> dict:
    day = _day(1, 36, DAY1)
    day["borrowers"] = [(f"BR-{n:03d}", STATES[n % 4], BANDS[n % 3], DAY1) for n in range(1, 37)]
    return day


def batch_two() -> dict:
    day = _day(37, 24, DAY2)
    day["borrowers"] = [(f"BR-{n:03d}", STATES[n % 4], BANDS[n % 3], DAY2) for n in range(37, 61)]
    # Three returning borrowers whose credit band moved since their first application.
    day["borrowers"] += [(f"BR-{n:03d}", STATES[n % 4], BANDS[0], DAY2) for n in (2, 5, 8)]
    for i, n in enumerate((2, 5, 8)):
        app = f"APP-9{n:03d}"
        day["events"].append((f"EV-9{n:03d}-S", app, f"BR-{n:03d}", "submitted", _t(DAY2, 400 + i), 12000))
        day["offers"].append((f"OF-9{n:03d}-0", app, LENDERS[i], 7.1 + i, _t(DAY2, 420 + i)))
    # The stream replays four events from yesterday.
    day["events"] += batch_one()["events"][:4]
    # One funding stamped before its own application, and one APR sent as basis points.
    day["events"].append(("EV-0040-X", "APP-0040", "BR-040", "funded", DAY1, 9000))
    day["offers"].append(("OF-0041-X", "APP-0041", "Cedar Lending", 899.0, _t(DAY2, 430)))
    return day
