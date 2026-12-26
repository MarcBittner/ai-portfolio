"""Writes the invented sample files: python tools/make_samples.py

The old invoices are priced here with Fractions, apart from the page's own engine (web/src/engine.ts).
When the page reproduces them to the cent, two separate implementations agree.
"""

import random
from collections import defaultdict
from datetime import UTC, date, datetime, timedelta
from fractions import Fraction
from pathlib import Path
from zoneinfo import ZoneInfo

OUT = Path(__file__).resolve().parents[1] / "web" / "src" / "samples"
ZONE = {"fernway": ZoneInfo("America/New_York"), "quillon": ZoneInfo("America/Los_Angeles")}
BOOKS = {
    "S": [(50_000, "1.20"), (200_000, "0.95"), (None, "0.80")],
    "M": [(100_000, "0.90"), (400_000, "0.72"), (None, "0.55")],
    "L": [(250_000, "0.64"), (1_000_000, "0.48"), (None, "0.36")],
}
# account, start, platform fee, discount %, minimum, book, usual units per event
FERNWAY = [
    ("Alder Clinics", "2026-03-01", 300, 0, 0, "S", 2400),
    ("Bayline Ferries", "2026-05-01", 300, 10, 0, "M", 6100),
    ("Cobalt Fitness", "2026-10-13", 240, 0, 0, "S", 1900),
    ("Dunmore Rentals", "2026-01-01", 500, 0, 200, "M", 7300),
    ("Eastgate Vets", "2026-02-01", 150, 20, 120, "S", 700),
    ("Fable Books", "2026-11-12", 240, 0, 0, "S", 2600),
    ("Granite Alarms", "2026-01-01", 900, 0, 0, "L", 16500),
    ("Harrow Dental", "2026-06-01", 300, 10, 0, "M", 5200),
    ("Inlet Parking", "2026-04-01", 150, 25, 160, "S", 900),
    ("Juniper Hotels", "2026-01-01", 900, 5, 0, "L", 21000),
    ("Kestrel Transit", "2026-07-01", 500, 0, 0, "M", 8800),
    ("Lumen Courier", "2026-03-01", 500, 0, 0, "M", 6400),
    ("Marlow Schools", "2026-10-20", 360, 0, 0, "M", 4700),
    ("Northfold Energy", "2026-01-01", 900, 12, 0, "L", 18800),
    ("Ostrava Print", "2026-08-01", 300, 0, 0, "S", 3100),
    ("Pinecrest Tutors", "2026-11-09", 300, 0, 0, "S", 2200),
    ("Quayside Foods", "2026-02-01", 300, 0, 100, "S", 1500),
    ("Redfern Lettings", "2026-09-01", 300, 8, 0, "M", 5600),
    ("Saltmarsh Events", "2026-11-17", 360, 0, 0, "M", 7700),
    ("Tallow Cosmetics", "2026-05-01", 150, 0, 0, "S", 1300),
    ("Umber Logistics", "2026-01-01", 900, 0, 0, "L", 24500),
    ("Verity Pharmacy", "2026-06-01", 300, 15, 250, "S", 1100),
    ("Wexcombe Water", "2026-04-01", 500, 0, 0, "M", 9400),
    ("Yarrow Insurance", "2026-03-01", 500, 10, 0, "M", 8100),
]
QUILLON = [
    ("Ashdown Media", "2026-02-01", 400, 0, 0, "M", 6800),
    ("Brightwell Labs", "2026-10-15", 400, 0, 0, "M", 5900),
    ("Corran Freight", "2026-01-01", 800, 10, 0, "L", 17400),
    ("Delphine Studio", "2026-05-01", 200, 0, 150, "S", 1400),
    ("Elmstead Radio", "2026-03-01", 200, 20, 140, "S", 800),
    ("Foxglove Travel", "2026-11-10", 400, 0, 0, "M", 7200),
    ("Garnet Mapping", "2026-01-01", 800, 0, 0, "L", 22800),
    ("Hollis Archive", "2026-06-01", 200, 5, 0, "S", 2700),
    ("Ironbark Survey", "2026-04-01", 400, 0, 0, "M", 8300),
    ("Jessamy Films", "2026-07-01", 800, 0, 0, "L", 19900),
    ("Kittiwake Audio", "2026-02-01", 200, 0, 0, "S", 1900),
    ("Larkhill Genomics", "2026-01-01", 800, 15, 0, "L", 26100),
    ("Mossdale Press", "2026-08-01", 200, 0, 0, "S", 2300),
    ("Netherby Sport", "2026-05-01", 400, 10, 0, "M", 6100),
]


def cents(value: Fraction) -> int:
    return int(value * 100 + Fraction(1, 2))


def billed_units(events, zone, month, keep_copies):
    """Received time in the customer's zone, copies dropped, each local day rounded up to the next 1,000."""
    seen, days = set(), defaultdict(int)
    for event_id, _account, _used, received, units in sorted(events, key=lambda e: e[3]):
        if event_id in seen and not keep_copies:
            continue
        seen.add(event_id)
        local = received.astimezone(zone)
        if (local.year, local.month) == month:
            days[local.date()] += units
    return sum(-(-units // 1000) * 1000 for units in days.values())


def old_total(row, events, zone, month, *, discount=None, start=None, keep_copies=False) -> int | None:
    _name, contract_start, fee, contract_discount, minimum, book, _ = row
    began = date.fromisoformat(start or contract_start)
    if (began.year, began.month) > month:
        return None
    share = 1 - Fraction(contract_discount if discount is None else discount, 100)
    units = billed_units(events, zone, month, keep_copies)
    price = next(Fraction(p) for top, p in BOOKS[book] if top is None or units <= top)
    usage = max(Fraction(units, 1000) * price, Fraction(minimum)) * share
    days = 30
    if (began.year, began.month) == month:
        last = 31 if month[1] == 10 else 30
        days = min(30, last - began.day + 1)
    return cents(Fraction(fee * days, 30)) + cents(usage)


def make_events(rows, zone, seed):
    rng = random.Random(seed)
    events, number = [], 1000
    for index, (name, start, *_rest, usual) in enumerate(rows):
        first = max(date.fromisoformat(start), date(2026, 10, 1))
        begin = datetime(first.year, first.month, first.day, 12, tzinfo=UTC)
        stop = datetime(2026, 12, 2, tzinfo=UTC)
        times = []
        while begin < stop:
            times.append((begin, rng.randint(1, 240)))
            begin += timedelta(hours=rng.randint(14, 34), minutes=rng.randint(0, 59))
            if zone is ZONE["quillon"]:  # this customer's own clients work in office hours
                begin = begin.replace(hour=rng.randint(14, 23))
        # Use close to the month's end: some falls between two midnights, some arrives days late.
        for edge in (date(2026, 11, 1), date(2026, 12, 1)):
            if first < edge:
                midnight = datetime(edge.year, edge.month, edge.day, tzinfo=UTC)
                if index % 3 != 2:
                    times.append((midnight + timedelta(hours=rng.choice([1, 2, 3]), minutes=rng.randint(1, 50)), 4))
                if index % 4 == 1:
                    times.append((midnight - timedelta(hours=rng.randint(9, 30)), rng.randint(2000, 4000)))
                if zone is ZONE["quillon"] and index % 2:
                    times.append((midnight + timedelta(hours=6, minutes=rng.randint(1, 50)), 4))
        mine = []
        for used, wait in sorted(times):
            number += 1
            units = int(usual * rng.uniform(0.45, 1.6))
            mine.append((f"u{number}", name, used, used + timedelta(minutes=wait), units))
        repeats = []
        for number_of_month in (10, 11) if index % 3 == 2 else ():
            repeats += rng.sample([e for e in mine if (e[3] - timedelta(hours=8)).month == number_of_month][1:-1] or mine, 2)
        for original in repeats:
            mine.append((*original[:3], original[3] + timedelta(minutes=rng.randint(1, 5)), original[4]))
        events += mine
    return sorted(events, key=lambda e: (e[3], e[0]))


def write(prefix, rows, seed, faults, credits):
    zone = ZONE[prefix]
    events = make_events(rows, zone, seed)
    mine = defaultdict(list)
    for event in events:
        mine[event[1]].append(event)
    stamp = "%Y-%m-%dT%H:%M:%SZ"
    files = {
        "usage": ["event_id,account,used_at,received_at,units"]
        + [f"{i},{a},{u.strftime(stamp)},{r.strftime(stamp)},{n}" for i, a, u, r, n in events],
        "contracts": ["account,start_date,platform_fee,discount_pct,minimum,tiers"]
        + [
            f"{n},{s},{f}.00,{d},{m}.00," + "|".join(f"{top or '*'}:{p}" for top, p in BOOKS[b])
            for n, s, f, d, m, b, _ in rows
        ],
    }
    for month, label in (((2026, 10), "october"), ((2026, 11), "november")):
        lines = ["account,month,total"]
        for row in rows:
            total = old_total(row, mine[row[0]], zone, month, **faults.get(row[0], {}))
            if total is not None:
                total += credits.get((row[0], month), 0)
                lines.append(f"{row[0]},{month[0]}-{month[1]},{total // 100}.{total % 100:02d}")
        files[label] = lines
    return {f"{prefix}-{name}.csv": "\n".join(lines) + "\n" for name, lines in files.items()}


def build():
    faults = {
        "Harrow Dental": {"discount": 15},
        "Pinecrest Tutors": {"start": "2026-11-04"},
        "Lumen Courier": {"keep_copies": True},
    }
    return write("fernway", FERNWAY, 326, faults, {("Ostrava Print", (2026, 11)): -3719}) | write(
        "quillon", QUILLON, 77, {"Hollis Archive": {"discount": 0}}, {}
    )


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for name, text in build().items():
        (OUT / name).write_text(text)
        print(name, text.count("\n") - 1, "rows")
