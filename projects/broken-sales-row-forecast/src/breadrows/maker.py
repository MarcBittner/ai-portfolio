"""Makes the invented bakeries, their history, their sales files and the broken lines.

The history (18 months of daily totals) is never stored: the seed brings it back.
Run `python -m breadrows.maker` to write the sales files again.
"""

import json
import math
import random
from datetime import date, timedelta
from pathlib import Path

DATA = Path(__file__).parent / "data"

TODAY = date(2026, 10, 14)
TOMORROW = TODAY + timedelta(days=1)
UPDATE = date(2026, 10, 5)
FILES_FROM = date(2026, 9, 24)
HISTORY_FROM = date(2025, 4, 5)

BREADS = ("Farm White", "Dark Rye", "Honey Spelt", "Seed Crown", "Seed Tin")
PRICE = {"Farm White": 360, "Dark Rye": 420, "Honey Spelt": 540, "Seed Crown": 480, "Seed Tin": 480}
OFFER_PRICE = {b: p * 8 // 10 for b, p in PRICE.items()}
BASE = {"Farm White": 55, "Dark Rye": 40, "Honey Spelt": 26, "Seed Crown": 32, "Seed Tin": 36}
SHORT = {"Farm White": "wht", "Dark Rye": "rye", "Honey Spelt": "splt", "Seed Crown": "crown",
         "Seed Tin": "tin"}
CUT = {"Farm White": "Farm Wh", "Dark Rye": "Dark R", "Honey Spelt": "Honey Sp",
       "Seed Crown": "Seed Cr", "Seed Tin": "Seed T"}
HOURS = ("07", "08", "09", "10", "11")
HOUR_WEIGHT = (0.15, 0.30, 0.25, 0.18, 0.12)
WEEKDAY = (0.90, 0.92, 0.96, 1.00, 1.15, 1.40, 0.80)

PAGE_SHOPS = ("Mill Lane", "Kiln Corner", "Old Pump", "Orchard Gate", "Bridge Step", "Lantern Row",
              "Well Square", "Ferry Walk", "Barn Door", "Clock Yard", "Willow Bend", "Copper Hill")
TROUBLED = PAGE_SHOPS[:4]
PAGE_SEED = 7
CHECK_SEEDS = {"check1": 101, "check2": 202}
CHECK_SHOPS = 15
PAGE_LINES = 8
CHECK_LINES = 4

KINDS = ("swapped", "comma", "no_qty", "merged", "lost_sign", "twice", "cut_name",
         "cut_same_price", "date_swapped", "hand_note")


def days(first, last):
    return [first + timedelta(n) for n in range((last - first).days + 1)]


def money(cents):
    sign = "-" if cents < 0 else ""
    return f"{sign}{abs(cents) // 100}.{abs(cents) % 100:02d}"


def line_text(day, hour, bread, qty, price):
    return f"{day.isoformat()};{hour};{bread};{qty};{money(price)};{money(qty * price)}"


def price_on(offers, day, bread):
    return OFFER_PRICE[bread] if (day.isoformat(), bread) in offers else PRICE[bread]


def _demand(rng, mu):
    return max(0, round(rng.gauss(mu, math.sqrt(mu))))


def shop_series(seed, name):
    """Daily lines of one shop. Returns (days -> records, offers, closed days, offline days)."""
    rng = random.Random(f"{seed}:{name}")
    scale = rng.uniform(0.7, 1.4)
    base = {b: BASE[b] * scale * rng.uniform(0.8, 1.2) for b in BREADS}
    level = 0.0
    records, offers, closed, offline = {}, set(), set(), set()
    for day in days(HISTORY_FROM, TOMORROW):
        level = 0.9 * level + rng.gauss(0, 0.06)
        if day < FILES_FROM and rng.random() < 0.02:
            offline.add(day)
        if rng.random() < 0.004 and day != TOMORROW:
            closed.add(day)
        if name == "Well Square" and day == date(2026, 10, 12):
            closed.add(day)
        rows = []
        for bread in BREADS:
            offer = rng.random() < 0.08
            if offer:
                offers.add((day.isoformat(), bread))
            mu = base[bread] * WEEKDAY[day.weekday()] * math.exp(level) * (1.35 if offer else 1.0)
            split = [0] * len(HOURS)
            for hour in rng.choices(range(len(HOURS)), HOUR_WEIGHT, k=_demand(rng, mu)):
                split[hour] += 1
            price = price_on(offers, day, bread)
            rows += [(HOURS[i], bread, q, price) for i, q in enumerate(split) if q]
        if rng.random() < 0.06:
            bread = rng.choice(BREADS)
            rows.append((rng.choice(HOURS[2:]), bread, -rng.randint(1, 3), price_on(offers, day, bread)))
        rows.sort(key=lambda r: (r[0], BREADS.index(r[1])))
        records[day] = [] if day in closed else rows
    return records, offers, closed, offline


def _closing(rows, unreadable=False):
    count, loaves = len(rows), sum(r[2] for r in rows)
    total = sum(r[2] * r[3] for r in rows)
    if unreadable:
        return f"TOTAL;{str(count)[:-1]}?;{loaves};{money(total)[:-3]}.??"
    return f"TOTAL;{count};{loaves};{money(total)}"


def _plan(rng, kinds, closed):
    """Which day gets which kind of fault."""
    open_days = [d for d in days(UPDATE, TODAY) if d not in closed]
    plan = []
    for kind in kinds:
        pool = [d for d in open_days if d.day <= 12 and d.day != d.month] if kind == "date_swapped" \
            else open_days
        plan.append((rng.choice(pool), kind))
    return plan


def _damage(rng, day, rows, kinds, offers):
    """Returns (file lines, truth by line index) for one day. Adds returns where a fault needs one."""
    rows = list(rows)
    marks = {}
    for kind in kinds:
        if kind == "lost_sign":
            bread = rng.choice(BREADS)
            rows.append(("11", bread, -rng.randint(1, 3), price_on(offers, day, bread)))
            marks[len(rows) - 1] = kind
    for kind in kinds:
        if kind == "lost_sign":
            continue
        free = [i for i, r in enumerate(rows) if r[2] > 1 and i not in marks and i + 1 not in marks]
        if kind == "cut_same_price":
            free = [i for i in free if rows[i][1].startswith("Seed") and rows[i][3] == 480
                    and (day.isoformat(), "Seed Crown") not in offers
                    and (day.isoformat(), "Seed Tin") not in offers] or free
        if kind in ("merged", "hand_note"):
            free = [i for i in free if i + 1 < len(rows) and i + 1 not in marks and i - 1 not in marks
                    and rows[i + 1][2] > 0 and (kind == "merged" or rows[i + 1][0] == rows[i][0])]
        if not free:
            continue
        i = rng.choice(free)
        marks[i] = kind
        if kind in ("merged", "hand_note"):
            marks[i + 1] = "joined"
    lines, truth = [], []
    for i, (hour, bread, qty, price) in enumerate(rows):
        kind = marks.get(i)
        good = line_text(day, hour, bread, qty, price)
        record = {"hour": hour, "bread": bread, "qty": qty, "cents": price}
        if kind is None:
            lines.append(good)
            continue
        if kind == "joined":
            continue
        fields = good.split(";")
        records = [record]
        if kind == "swapped":
            fields[3], fields[4] = fields[4], fields[3]
        elif kind == "comma":
            fields[4], fields[5] = fields[4].replace(".", ","), fields[5].replace(".", ",")
        elif kind == "no_qty":
            fields[3] = ""
        elif kind == "lost_sign":
            fields[3], fields[5] = fields[3].lstrip("-"), fields[5].lstrip("-")
            fields.append("RET")
        elif kind == "cut_name":
            fields[2] = CUT[bread]
        elif kind == "cut_same_price":
            fields[2] = "Seed" if bread.startswith("Seed") else CUT[bread]
        elif kind == "date_swapped":
            fields[0] = f"{day.year}-{day.day:02d}-{day.month:02d}"
        text = ";".join(fields)
        if kind == "twice":
            lines.append(good)
            records = []
        elif kind == "merged":
            h2, b2, q2, p2 = rows[i + 1]
            text = good + line_text(day, h2, b2, q2, p2)
            records = [record, {"hour": h2, "bread": b2, "qty": q2, "cents": p2}]
        elif kind == "hand_note":
            h2, b2, q2, p2 = rows[i + 1]
            text = f"{qty} {SHORT[bread]}, {q2} {SHORT[b2]}, card"
            records = [record, {"hour": h2, "bread": b2, "qty": q2, "cents": p2}]
        truth.append({"line": len(lines), "kind": kind, "records": records})
        lines.append(text)
    return rows, lines, truth


def make_shop(seed, name, kinds, bad_total):
    """The files of one shop: {day: {lines, total, truth, sold}}."""
    records, offers, closed, _ = shop_series(seed, name)
    rng = random.Random(f"{seed}:{name}:faults")
    plan = _plan(rng, kinds, closed)
    unreadable = rng.choice([d for d, _ in plan]) if bad_total and plan else None
    files = {}
    for day in days(FILES_FROM, TODAY):
        todays = [k for d, k in plan if d == day]
        rows, lines, truth = _damage(rng, day, records[day], todays, offers)
        files[day] = {"lines": lines, "total": _closing(rows, day == unreadable), "truth": truth}
    return files, offers, {b: sum(r[2] for r in records[TOMORROW] if r[1] == b) for b in BREADS}


def shop_sets():
    """Every shop whose files are stored: set name -> [(shop, seed, kinds, bad_total)]."""
    sets = {}
    rng = random.Random(PAGE_SEED)
    deck = list(KINDS) * 4
    rng.shuffle(deck)
    page = []
    for n, name in enumerate(PAGE_SHOPS):
        kinds = deck[n * PAGE_LINES: (n + 1) * PAGE_LINES] if name in TROUBLED else []
        page.append((name, PAGE_SEED, kinds, name == TROUBLED[2]))
    sets["page"] = page
    for set_name, seed in CHECK_SEEDS.items():
        rng = random.Random(seed)
        deck = list(KINDS) * (CHECK_SHOPS * CHECK_LINES // len(KINDS))
        rng.shuffle(deck)
        sets[set_name] = [
            (f"Check shop {n + 1 + (CHECK_SHOPS if set_name == 'check2' else 0)}", seed,
             deck[n * CHECK_LINES: (n + 1) * CHECK_LINES], n % 7 == 3)
            for n in range(CHECK_SHOPS)
        ]
    return sets


def write(root=DATA):
    for set_name, shops in shop_sets().items():
        folder = root / set_name
        folder.mkdir(parents=True, exist_ok=True)
        truth = {}
        for name, seed, kinds, bad_total in shops:
            files, offers, sold = make_shop(seed, name, kinds, bad_total)
            text = []
            for day, file in files.items():
                text += [f"FILE;{day.isoformat()}", *file["lines"], file["total"]]
            (folder / f"{slug(name)}.txt").write_text("\n".join(text) + "\n")
            truth[name] = {
                "offers": sorted(f"{d};{b}" for d, b in offers if d >= FILES_FROM.isoformat()),
                "broken": {d.isoformat(): f["truth"] for d, f in files.items() if f["truth"]},
                "sold_tomorrow": sold,
            }
        # The offers are published beforehand; the rest of truth.json is only for scoring.
        (folder / "offers.json").write_text(json.dumps(
            {name: entry.pop("offers") for name, entry in truth.items()}, indent=0) + "\n")
        (folder / "truth.json").write_text(json.dumps(truth, separators=(",", ":")) + "\n")


def slug(name):
    return name.lower().replace(" ", "-")


if __name__ == "__main__":
    write()
