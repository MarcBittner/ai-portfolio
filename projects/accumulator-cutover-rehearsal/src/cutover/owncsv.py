"""A visitor's own claims, as CSV, in place of the sample."""
import csv
import io
import re
from datetime import datetime

from .run import DAY, DAYS, World
from .stores import Event

COLUMNS = ["time", "type", "claim", "version", "member", "service_year", "deductible", "out_of_pocket"]
TYPES = ("claim", "pharmacy", "lookup")
MAX_ROWS = 6000
DAY_ONE = datetime(2026, 11, 2)
BEGIN, END = datetime(2026, 1, 1), datetime(2026, 11, 30)


class BadClaims(ValueError):
    pass


def cents(raw: str) -> int | None:
    if not re.fullmatch(r"\d{1,6}(\.\d{1,2})?", raw):
        return None
    whole, _, rest = raw.partition(".")
    return int(whole) * 100 + int(rest.ljust(2, "0") or 0)


def parse(text: str) -> World:
    text = text.lstrip("\ufeff").strip()
    if not text:
        raise BadClaims("Paste some claims first.")
    head = text.split("\n", 1)[0]
    try:
        rows = list(csv.reader(io.StringIO(text), delimiter=max(",;\t", key=head.count)))
    except csv.Error as e:
        raise BadClaims(f"This is not a CSV file: {e}.") from e
    header = [h.strip().lower() for h in rows[0]]
    if lacking := [c for c in COLUMNS if c not in header]:
        raise BadClaims(f"The first line must name the columns {', '.join(COLUMNS)}. Not there: {', '.join(lacking)}.")
    if len(rows) - 1 > MAX_ROWS:
        raise BadClaims(f"That is {len(rows) - 1:,} lines. At most {MAX_ROWS:,} fit.")
    found, faults = [], []
    owner: dict[str, tuple[str, str]] = {}
    for n, cells in enumerate(rows[1:], 2):
        if not any(c.strip() for c in cells):
            continue
        d = dict.fromkeys(COLUMNS, "") | dict(zip(header, (c.strip() for c in cells), strict=False))
        try:
            when = datetime.fromisoformat(d["time"]).replace(tzinfo=None)
        except ValueError:
            when = None
        kind, lookup = d["type"].lower(), d["type"].lower() == "lookup"
        ded, oop = cents(d["deductible"]), cents(d["out_of_pocket"])
        if when is None or not BEGIN <= when < END:
            faults.append(f"line {n}: time must look like 2026-11-03 14:30 and lie between 1 January and 29 November 2026")
        elif kind not in TYPES:
            faults.append(f"line {n}: type must be {', '.join(TYPES)}")
        elif not re.fullmatch(r"[A-Za-z0-9]{1,12}-[A-Za-z0-9]{1,6}", d["member"]):
            faults.append(f"line {n}: member must be family and person, like F001-2")
        elif not lookup and not re.fullmatch(r"[\w-]{1,30}", d["claim"]):
            faults.append(f"line {n}: claim needs a number")
        elif not lookup and not re.fullmatch(r"[1-9]\d?", d["version"]):
            faults.append(f"line {n}: version must be 1, 2, 3 ...")
        elif not lookup and not re.fullmatch(r"20\d\d", d["service_year"]):
            faults.append(f"line {n}: service_year must be a year like 2026")
        elif not lookup and (ded is None or oop is None):
            faults.append(f"line {n}: deductible and out_of_pocket must be amounts like 125.50")
        elif not lookup and owner.setdefault(d["claim"], (d["member"], d["service_year"])) != (d["member"], d["service_year"]):
            who, year = owner[d["claim"]]
            faults.append(f"line {n}: claim {d['claim']} was for {who} in {year} further up. A correction keeps the member and the year")
        else:
            t = int((when - DAY_ONE).total_seconds() // 60)
            found.append((t, n, kind, d, ded or 0, oop or 0))
    if faults:
        raise BadClaims("Not read. " + "; ".join(faults[:4]) + (f"; and {len(faults) - 4} more" if len(faults) > 4 else "") + ".")
    if not any(k != "lookup" for _, _, k, *_ in found):
        raise BadClaims("There is no claim in it.")
    return World(*split(found))


def split(found: list[tuple]) -> tuple[list[Event], list[Event]]:
    amounts: dict[tuple[str, int], tuple[int, int]] = {}
    events = []
    for t, _, kind, d, ded, oop in sorted(found, key=lambda x: (x[0], x[1])):
        if kind == "lookup":
            events.append(Event(t, kind, "", 0, d["member"], 0, 0, 0, 0, 0))
            continue
        claim, version = d["claim"], int(d["version"])
        was = next((amounts[claim, v] for v in range(version - 1, 0, -1) if (claim, v) in amounts), (0, 0))
        amounts[claim, version] = ded, oop
        events.append(Event(t, kind, claim, version, d["member"], int(d["service_year"]), ded, oop, *was))
    if not any(e.kind == "lookup" and e.t >= 0 for e in events):
        # nobody asks in this file, so every member is asked once a day at noon
        people = sorted({e.member for e in events})
        events += [Event((day * DAY) + 720, "lookup", "", 0, m, 0, 0, 0, 0, 0) for day in range(DAYS) for m in people[:200]]
        events.sort(key=lambda e: e.t)
    return [e for e in events if e.t < 0], [e for e in events if e.t >= 0]
