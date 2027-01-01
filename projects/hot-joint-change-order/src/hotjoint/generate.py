"""Made-up records from a fixed seed, in the shape of parts and ERP exports."""

import random
from datetime import date, timedelta

JOINTS = 18
ARRIVED, BINS_MIXED_UNTIL = date(2026, 8, 31), date(2026, 10, 9)
REPORTS = {"main": {"seed": 7, "kind": "washer"}, "second": {"seed": 11, "kind": "untold"}}
ITEMS = [
    ("WSH-A1", "Spring washer, first maker", "Maker One", "M1-500-BV", "first", 1.10, 9, 640),
    ("WSH-B2", "Spring washer, second maker", "Maker Two", "M2-12C", "second", 0.38, 3, 2900),
    ("WSH-C3", "Spring washer, third maker", "Maker Three", "M3-5013", "third", 0.72, 6, 0),
]
SAFETY = [
    ("Product", "Power cabinet PX-400"), ("Rated current", "400 A"), ("Bar", "Copper"),
    ("Bar plating", "Tin"), ("Bolt", "1/2-13 steel, grade 5"), ("Bolted joints with a spring washer", JOINTS),
    ("Flat washers", "Steel, one on each side"), ("Spring washer allowed", "WSH-A1"),
    ("Spring washer allowed", "WSH-B2"), ("Tightening value, foot-pounds", 55),
    ("Highest temperature rise of the joint, °C", 50), ("Nut", "1/2-13 steel"),
]
RATES = {
    "plant_hour": 85, "field_hour": 140, "swap_plant_hours": 3, "tighten_plant_hours": 0.5,
    "swap_field_hours": 4, "tighten_field_hours": 1, "swap_visit": 900, "tighten_visit": 350,
    "look_visit": 300, "look_plant_hours": 0.5, "swap_cabinets_per_week": 8, "tighten_cabinets_per_week": 24,
    "lab_fee": 18000, "lab_weeks": 10, "harder_ft_lb": 70, "cabinets_per_year": 360,
    "bench_rounds": 200, "bench_limit_percent": 10,
}


def _csv(header, rows):
    return "\n".join([header, *(",".join(map(_cell, r)) for r in rows)]) + "\n"


def _cell(value):
    text = str(value)
    return f'"{text}"' if "," in text else text


def _bench(rng):
    rows = []
    # Average rise in percent after 100 and after 200 rounds.
    for item, value, rise in (("WSH-B2", 55, (17, 34)), ("WSH-A1", 55, (2, 3)), ("WSH-B2", 70, (5, 19))):
        for joint in range(1, 7):
            before = round(rng.uniform(4.6, 5.4), 2)
            for rounds, mean in zip((100, 200), rise, strict=True):
                after = round(before * (1 + (mean + rng.uniform(-1.5, 1.5)) / 100), 2)
                rows.append((item, value, joint, rounds, before, after))
    return rows


def make_case(seed, kind):
    """(CSV files, the truth). kind: washer, tool, both or untold."""
    rng = random.Random(seed)
    days = [d for i in range(423) if (d := date(2025, 11, 3) + timedelta(i)).weekday() < 5]
    total = rng.randint(414, 428)
    building, ready = rng.randint(12, 16), rng.randint(8, 11)
    orders, made = [], 0
    while made < total:
        n = min(rng.randint(3, 6), total - made)
        orders.append((f"WO-{4100 + len(orders)}", made, n, days[made * len(days) // total]))
        made += n

    cabinets, issues, scans, washer, off_station = [], [], [], {}, 0
    for wo, start, n, day in orders:
        if day < ARRIVED:
            mix = "A"
        elif day <= BINS_MIXED_UNTIL:
            mix = rng.choices(("A", "B", "mixed"), (35, 35, 30))[0]
        else:
            mix = "B"
        if mix == "A":
            station = rng.choices("1234", (27, 27, 19, 27))[0]
        elif kind == "untold":
            # Only two small work orders with the second washer ran anywhere else.
            station = "3"
            if mix == "B" and off_station < 2:
                station, off_station = "124"[off_station], off_station + 1
        else:
            station = rng.choices("1234", (12, 12, 64, 12))[0]
        got = {"A": ["first"] * n, "B": ["second"] * n}.get(mix)
        if got is None:
            k = rng.randint(1, n - 1)
            got = ["second"] * k + ["first"] * (n - k)
            rng.shuffle(got)
        month = f"{day:%y%m}"
        for role, item, lot in (("first", "WSH-A1", f"A{month}"), ("second", "WSH-B2", f"B{month}")):
            if role in got:
                issues.append((wo, item, lot, got.count(role) * JOINTS))
        noted = mix == "mixed" and rng.random() < 0.3
        for i in range(n):
            index = start + i
            serial = f"PC-{1001 + index}"
            status = ("building" if index >= total - building
                      else "ready" if index >= total - building - ready else "customer")
            cabinets.append((wo, serial, day.isoformat(), station, status))
            washer[serial] = got[i]
            if noted:
                item = "WSH-B2" if got[i] == "second" else "WSH-A1"
                scans.append((serial, item, ("B" if got[i] == "second" else "A") + month))

    older = [c[1] for c in cabinets if c[2] < ARRIVED.isoformat() and c[4] == "customer"]
    spares, kit_second = [], set()
    for number, serial in enumerate(sorted(rng.sample(older, 13))):
        shipped = ARRIVED + timedelta(rng.randint(14, 100))
        second = number % 3 != 0
        spares.append((f"SO-{7200 + number}", shipped.isoformat(), serial,
                       "WSH-B2" if second else "WSH-A1", "B2609" if second else "A2607", JOINTS))
        if second:
            kit_second.add(serial)

    station_of = {c[1]: c[3] for c in cabinets}
    has_second = {s for s, role in washer.items() if role == "second"} | kit_second
    reported = rng.choice([c[1] for c in cabinets if c[4] == "customer" and c[3] == "3"
                           and washer[c[1]] == "second" and c[2] > BINS_MIXED_UNTIL.isoformat()])
    readings = []
    for _, serial, day, station, status in cabinets:
        if status != "customer" or serial == reported:
            continue
        if kind == "untold" and serial in has_second and station != "3":
            continue
        if rng.random() > (0.75 if day < ARRIVED.isoformat() else 0.6):
            continue
        second, at_3 = serial in has_second, station == "3"
        if kind == "tool":
            p = 0.45 if at_3 else 0.02
        elif kind == "both":
            p = 1 - (1 - (0.4 if second else 0.02)) * (1 - (0.4 if at_3 else 0))
        else:
            p = 0.5 if second else 0.02
        load = rng.randint(18, 90)
        full = rng.uniform(40, 85) if rng.random() < p else rng.uniform(1, 18)
        check = date(2026, 12, 28) - timedelta(rng.randint(0, 80))
        readings.append((serial, check.isoformat(), load, round(full * (load / 100) ** 2, 1)))
    readings.append((reported, "2026-12-29", 72, 38.4))

    truth = set()
    if kind in ("washer", "both", "untold"):
        truth |= has_second
    if kind in ("tool", "both"):
        truth |= {s for s, n in station_of.items() if n == "3"}
    files = {
        "items": _csv("Item Number,Description,Manufacturer,Manufacturer Part Number,Role,"
                      "Unit Price USD,Lead Time Weeks,On Hand", ITEMS),
        "work_orders": _csv("Work Order,Serial Number,Build Date,Station,Status", cabinets),
        "issues": _csv("Work Order,Item Number,Lot,Quantity", issues),
        "scans": _csv("Serial Number,Item Number,Lot", scans),
        "spares": _csv("Sales Order,Ship Date,Serial Number,Item Number,Lot,Quantity", spares),
        "readings": _csv("Serial Number,Check Date,Load Percent,Above Neighbours C", readings),
        "report": _csv("Serial Number,Found On,Load Percent,Above Neighbours C,Note",
                       [(reported, "2026-12-29", 72, 38.4, "Yearly heat-camera check")]),
        "safety_file": _csv("Line,Subject,Value", [(i, *row) for i, row in enumerate(SAFETY, 1)]),
        "rates": _csv("Rate,Value", RATES.items()),
        "bench": _csv("Item Number,Tightening ft-lb,Joint,Rounds,Before uOhm,After uOhm", _bench(rng)),
    }
    return files, {"affected": truth - {reported}}


def write(root):
    for name, spec in REPORTS.items():
        files, _ = make_case(**spec)
        (root / name).mkdir(parents=True, exist_ok=True)
        for table, text in files.items():
            (root / name / f"{table}.csv").write_text(text)


if __name__ == "__main__":
    from .records import DATA

    write(DATA)
