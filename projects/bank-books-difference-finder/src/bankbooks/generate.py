"""Made-up month files, each written with the true bank line of every book entry beside it.

Run `python -m bankbooks.generate` to write them again. Same seed, same bytes.
"""

import csv
import io
import random
from pathlib import Path

DATA = Path(__file__).parent / "data"
OPENING = 1_842_055

DECEMBER = {
    "name": "2026-12",
    "seed": 12,
    "month": 12,
    "days": 31,
    "day_first": True,
    "suppliers": [
        "Alder Roofing", "Birch Linen Service", "Cedar Farm Produce", "Dunmore Paper Goods",
        "Elm Street Glass", "Fernhill Dairy", "Granite Tool Supply", "Hazel Print Works",
        "Ivy Lane Freight", "Juniper Electric", "Kestrel Packaging", "Larch Hardware Wholesale",
        "Maple Water Works", "Nettle Cleaning", "Oakridge Fuel", "Poplar Signs",
    ],
    "customers": [
        "Quarry Road School", "Rowan Bakery", "Sorrel Garden Club", "Thistle Inn",
        "Upland Builders", "Vetch Community Hall",
    ],
    "amounts": (1_500, 240_000),
    "check_numbers_from": None,
}

# The second month: other seed, other names, other amount range. The rules were not tuned on it.
NOVEMBER = {
    "name": "2026-11",
    "seed": 2711,
    "month": 11,
    "days": 30,
    "day_first": False,
    "suppliers": [
        "Amber Quarry Stone", "Bluefin Ice", "Copper Kettle Coffee", "Driftwood Timber",
        "Evergreen Seed Store", "Foxglove Florist Supply", "Gannet Marine Paint",
        "Heron Waste Hauling", "Indigo Textile", "Jackdaw Security", "Kingfisher Pumps",
        "Lapwing Insurance Desk",
    ],
    "customers": ["Marten Sports Club", "Newt Nursery", "Osprey Lodge", "Plover Cafe"],
    "amounts": (2_700, 410_000),
    "check_numbers_from": 5301,
}


def generate(spec):
    """Return the three files of one month as text: bank, books, truth."""
    rng = random.Random(spec["seed"])
    last = spec["days"]
    used = {4_500, 32_000, 86_240, 125_000, 189_000, 198_000}
    entries, lines = [], []

    def amount(money_in=False):
        low, high = spec["amounts"]
        if money_in:
            low, high = high, 3 * high
        while True:
            cents = rng.randrange(low, high, 5)
            if cents not in used:
                used.add(cents)
                return cents

    def entry(day, kind, party, cents, line=None, number=None):
        made = {"day": day, "kind": kind, "party": party, "amount": cents, "line": line, "no": number}
        entries.append(made)
        return made

    def bank(day, text, cents, number=None):
        made = {"day": day, "text": text, "amount": cents, "no": number}
        lines.append(made)
        return made

    # Checks, in the order they were written. The pair near the month end is placed by hand:
    # two checks of one amount, two days apart, and only the first is cashed.
    checks = [{"day": 1 + i * (last - 5) // 100, "amount": None} for i in range(100)]
    first = {"day": last - 5, "amount": 125_000, "party": "first twin", "cash": last - 1}
    second = {"day": last - 3, "amount": 125_000, "party": "second twin", "cash": None}
    between = [{"day": last - 5, "amount": None}, {"day": last - 4, "amount": None}]
    late = [{"day": last - 3, "amount": None}, {"day": last - 2, "amount": None},
            {"day": last - 1, "amount": None, "cash": None}]
    checks = checks + [first, *between, second, *late]
    first["party"] = spec["suppliers"][5]
    second["party"] = spec["suppliers"][0]
    for check in checks:
        check.setdefault("party", rng.choice(spec["suppliers"]))
        check.setdefault("cash", min(last, check["day"] + rng.randint(1, 9)))
    start = spec["check_numbers_from"] or 2038 - checks.index(first)
    for i, check in enumerate(checks):
        check["no"] = start + i

    # One check entered with two digits swapped.
    wrong = checks.index(first) - 19
    swapped = checks[wrong]
    swapped["amount"], swapped["cashed_as"] = 189_000, 198_000
    swapped["cash"] = min(last, swapped["day"] + 4)
    checks[-1]["amount"] = 86_240

    # Eight groups of checks with equal amounts, written within a few days of each other.
    plain = [i for i in range(2, 96) if i != wrong]
    taken = set()
    for size in (3, 2, 2, 2, 3, 2, 2, 2):
        while True:
            start_at = rng.choice(plain)
            group = [start_at + 4 * k for k in range(size)]
            if all(g in plain and g not in taken for g in group):
                break
        taken.update(group)
        shared = amount()
        for g in group:
            checks[g]["amount"] = shared

    # A few checks the bank lists without their number.
    unnumbered = rng.sample([i for i in plain if i not in taken], 6)
    for i in unnumbered:
        checks[i]["cash"] = min(last, checks[i]["day"] + rng.randint(1, 4))
        checks[i]["unnumbered"] = True

    for check in checks:
        check["amount"] = check["amount"] or amount()
        line = None
        if check["cash"]:
            number = None if check.get("unnumbered") else check["no"]
            line = bank(check["cash"], "CHECK", -check.get("cashed_as", check["amount"]), number)
        entry(check["day"], "check", check["party"], -check["amount"], line, check["no"])

    # Card sales: four in the books on a day, one line at the bank a day or two later.
    for day in sorted(rng.sample(range(1, last - 2), 20)):
        while True:
            sales = [rng.randrange(900, 60_000, 5) for _ in range(4)]
            if sum(sales) not in used and not used.intersection(sales):
                break
        used.add(sum(sales))
        used.update(sales)
        line = bank(day + rng.randint(1, 2), "CARD SALES DEPOSIT", sum(sales))
        for terminal, cents in enumerate(sales, 1):
            entry(day, "card", f"Card sale, till {terminal}", cents, line)

    def electronic(day, cents, party, delay):
        paid = min(last, day + delay)
        if cents > 0:
            line = bank(paid, f"TRANSFER FROM {party.upper()}", cents)
            entry(day, "deposit", party, cents, line)
        else:
            line = bank(paid, f"DIRECT DEBIT {party.upper()}", cents)
            entry(day, "debit", party, cents, line)

    # Two groups of equal electronic payments on different days.
    for day in (rng.randint(3, 9), rng.randint(14, 20)):
        shared = amount()
        electronic(day, -shared, spec["suppliers"][3], 1)
        electronic(day + 3, -shared, spec["suppliers"][4], 2)

    # Two payments of one amount on one day, and one line at the bank that names neither.
    paid = bank(16, "ELECTRONIC PAYMENT", -32_000)
    entry(14, "debit", spec["suppliers"][1], -32_000, paid)
    entry(14, "debit", spec["suppliers"][2], -32_000)

    while len(entries) < 460:
        day = rng.randint(1, last)
        if rng.random() < 0.3:
            electronic(day, amount(money_in=True), rng.choice(spec["customers"]), rng.randint(0, 3))
        else:
            electronic(day, -amount(), rng.choice(spec["suppliers"]), rng.randint(0, 3))

    bank(last, "MONTHLY SERVICE FEE", -4_500)
    if spec["name"] == "2026-11":
        # The bank took one check twice. No rule here explains that.
        again = next(line for line in lines if line["text"] == "CHECK" and line["no"] and line["day"] < 20)
        bank(again["day"] + 6, "CHECK", again["amount"], again["no"])

    return _files(spec, rng, entries, lines)


def money(cents):
    sign = "-" if cents < 0 else ""
    return f"{sign}{abs(cents) // 100}.{abs(cents) % 100:02d}"


def bank_date(spec, day):
    first, second = (day, spec["month"]) if spec["day_first"] else (spec["month"], day)
    return f"{first:02d}/{second:02d}/2026"


def _csv(rows):
    out = io.StringIO()
    csv.writer(out, lineterminator="\n").writerows(rows)
    return out.getvalue()


def _files(spec, rng, entries, lines):
    rng.shuffle(lines)
    lines.sort(key=lambda line: line["day"])
    rng.shuffle(entries)
    entries.sort(key=lambda made: made["day"])
    number_of = {id(line): i for i, line in enumerate(lines, 1)}

    closing = OPENING + sum(line["amount"] for line in lines)
    bank_rows = [["type", "date", "description", "check_no", "amount"],
                 ["OPENING", bank_date(spec, 1), "Opening balance", "", money(OPENING)]]
    bank_rows += [["LINE", bank_date(spec, line["day"]), line["text"], line["no"] or "", money(line["amount"])]
                  for line in lines]
    bank_rows.append(["CLOSING", bank_date(spec, spec["days"]), "Closing balance", "", money(closing)])

    book_rows = [["entry_id", "date", "kind", "check_no", "party", "amount"],
                 ["0", f"2026-{spec['month']:02d}-01", "opening", "", "Opening balance", money(OPENING)]]
    truth_rows = [["entry_id", "bank_line"]]
    for i, made in enumerate(entries, 1):
        date = f"2026-{spec['month']:02d}-{made['day']:02d}"
        book_rows.append([i, date, made["kind"], made["no"] or "", made["party"], money(made["amount"])])
        truth_rows.append([i, number_of[id(made["line"])] if made["line"] else ""])
    return {"bank.csv": _csv(bank_rows), "books.csv": _csv(book_rows), "truth.csv": _csv(truth_rows)}


def savings_file():
    """A second account of the same shop, whose bank still writes the month first."""
    moves = [(3, "TRANSFER IN", 250_000), (5, "TRANSFER IN", 40_000), (17, "TRANSFER OUT", -90_000),
             (28, "INTEREST", 1_215)]
    rows = [["type", "date", "description", "check_no", "amount"],
            ["OPENING", "12/01/2026", "Opening balance", "", money(500_000)]]
    rows += [["LINE", f"12/{day:02d}/2026", text, "", money(cents)] for day, text, cents in moves]
    closing = 500_000 + sum(cents for _, _, cents in moves)
    rows.append(["CLOSING", "12/31/2026", "Closing balance", "", money(closing)])
    return _csv(rows)


def write(target=DATA):
    for spec in (DECEMBER, NOVEMBER):
        folder = Path(target) / spec["name"]
        folder.mkdir(parents=True, exist_ok=True)
        for name, text in generate(spec).items():
            (folder / name).write_text(text)
    (Path(target) / "savings-2026-12.csv").write_text(savings_file())


if __name__ == "__main__":
    write()
