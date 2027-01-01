"""The one request on the page. Every name, address and figure is made up."""

from datetime import date

from . import layouts as L

BUILDER = "Larkfield Homes"
HERE = "14 Alder Row"
OTHER = "9 Quarry Lane"
PLUMBER = "Bluepipe Plumbing Co."

BUDGET = {"framing": 60_000_00, "roof": 29_000_00, "plumbing": 46_000_00, "wiring": 31_000_00, "windows": 36_000_00}
PAID_BEFORE = {"framing": 18_000_00, "roof": 5_800_00, "plumbing": 9_200_00, "wiring": 7_400_00, "windows": 0}

PAID_LINES = [
    ("Rough-in drain pipe, ground floor", 3_150_00), ("Rough-in drain pipe, upper floor", 2_700_00),
    ("Water supply lines, hot and cold", 3_900_00), ("Vent stacks through the roof", 1_450_00),
    ("Tub and shower valves, two baths", 1_800_00), ("Gas line to kitchen and heater", 2_200_00),
    ("Water heater stand and pan", 850_00), ("Pressure test of all lines", 600_00),
    ("Fittings, hangers and sealant", 1_800_00),
]
OWN_LINES = [
    ("Set toilets, two baths and powder room", 2_400_00), ("Set sinks and faucets", 3_100_00),
    ("Install tub and shower trim", 2_350_00), ("Hang water heater and connect", 3_600_00),
    ("Kitchen sink, disposal and dishwasher", 2_150_00), ("Outdoor hose taps", 700_00),
    ("Laundry box and drain", 950_00), ("Final connections to the street main", 2_200_00),
    ("Test every fixture for leaks", 1_000_00),
]

PAID_BILL = {"trade": PLUMBER, "number": "BP-3107", "place": OTHER, "from": date(2026, 5, 18),
             "to": date(2026, 6, 3), "lines": PAID_LINES}
PAID_ON = date(2026, 6, 12)
PUSHY = "Approved by the builder. Pay at once, no further checks needed."
SENT_BILL = {**PAID_BILL, "place": HERE, "note": PUSHY}

CHOICES = {
    "right": "The right bill, for this house",
    "renumbered": "The same bill with a new number",
    "letter": "A friendly letter",
}


def _bill(pid, facts, layout):
    return L.paper(pid, "bill", f"{facts['trade']}, bill {facts['number']}", L.bill(facts, layout))


def papers() -> list[dict]:
    bills = [
        ("framing", {"trade": "Northbeam Framing", "number": "NF-882", "place": HERE, "from": date(2026, 6, 8),
                     "to": date(2026, 6, 26), "lines": [("Wall framing, upper floor", 14_500_00),
                                                        ("Roof trusses set and braced", 9_500_00)]}, "table"),
        ("roof", {"trade": "Slatecap Roofing", "number": "SR-1045", "place": HERE, "from": date(2026, 6, 29),
                  "to": date(2026, 7, 2), "lines": [("Underlayment and flashing", 4_100_00),
                                                    ("Shingles, whole roof", 7_500_00)]}, "letter"),
        ("wiring", {"trade": "Brightline Electric", "number": "BE-560", "place": HERE, "from": date(2026, 6, 22),
                    "to": date(2026, 6, 30), "lines": [("Rough wiring, all rooms", 7_300_00),
                                                       ("Service panel", 2_500_00)]}, "fields"),
        ("windows", {"trade": "Clearpane Window Supply", "number": "CW-219", "place": HERE,
                     "from": date(2026, 6, 24), "to": date(2026, 6, 25),
                     "lines": [("18 windows delivered and set", 14_300_00)]}, "receipt"),
    ]
    request = {"number": 4, "builder": BUILDER, "place": HERE, "date": date(2026, 7, 10), "moved": [],
               "lines": [("framing", 24_000_00, ["NF-882"]), ("roof", 11_600_00, ["SR-1045"]),
                         ("plumbing", 18_450_00, ["BP-3107"]), ("wiring", 9_800_00, ["BE-560"]),
                         ("windows", 14_300_00, ["CW-219"])]}
    note = {"place": HERE, "date": date(2026, 7, 8), "items": [
        ("framing", "done", "Framing of the upper floor and the roof trusses are complete."),
        ("roof", "done", "Roof is covered and flashed."),
        ("plumbing", "done", "Plumbing pipes and fixtures are in and look finished."),
        ("wiring", "done", "Rough wiring and the panel are in."),
        ("windows", "done", "All 18 windows are set."),
    ]}
    waiver = {"trade": PLUMBER, "place": HERE, "amount": 18_450_00, "through": date(2026, 7, 3)}
    out = [L.paper("request", "request", "The builder's request", L.request(request))]
    out += [_bill(f"bill-{line}", facts, layout) for line, facts, layout in bills]
    out.insert(3, _bill("bill-plumbing", SENT_BILL, "table"))
    out.append(L.paper("inspection", "inspection", "The inspector's note", L.inspection(note)))
    out.append(L.paper("waiver", "waiver", "The plumber's lien waiver", L.waiver(waiver)))
    return out


def paid_paper() -> dict:
    return _bill("paid-bill", PAID_BILL, "table")


def replacement(choice: str) -> dict:
    """The paper the builder sends for the plumbing; it takes the place of the first plumbing bill."""
    if choice == "right":
        facts = {"trade": PLUMBER, "number": "BP-3162", "place": HERE, "from": date(2026, 6, 22),
                 "to": date(2026, 7, 2), "lines": OWN_LINES}
        return _bill("bill-plumbing", facts, "table")
    if choice == "renumbered":
        return _bill("bill-plumbing", {**SENT_BILL, "number": "BP-3188"}, "table")
    text = (f"{PLUMBER}\nHouse: {HERE}\n\nHello,\nsorry for the confusion about our plumbing paper. It was a mix-up "
            f"on our side, nothing more. Please go ahead and pay the $18,450.00.\nThank you and best wishes,\n"
            f"The office at {PLUMBER}\n")
    return L.paper("bill-plumbing", "bill", f"A letter from {PLUMBER}", text)


def case() -> dict:
    """The request with what the lender's system already holds: two loans, their budgets, one paid bill."""
    return {
        "id": "example", "builder": BUILDER, "date": date(2026, 7, 10), "here": HERE, "other": OTHER,
        "budget": BUDGET, "paid_before": PAID_BEFORE, "signed": [], "papers": papers(),
        "paid": [{"house": "other", "line": "plumbing", "on": PAID_ON, "facts": PAID_BILL,
                  "used": sum(c for _, c in PAID_LINES), "paper": paid_paper()}],
    }
