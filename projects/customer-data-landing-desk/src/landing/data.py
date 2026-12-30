"""Five made-up files from a made-up customer, built the same way on every start."""

import random
from datetime import date, timedelta

CUSTOMER = "Harbor Foundry Group"
RATES = {"USD": 1.0, "EUR": 1.10, "GBP": 1.27}

COST_CENTRES = [
    ("CC-100", "Harbor Foundry Group", ""),
    ("CC-200", "Castings", "CC-100"),
    ("CC-210", "Foundry operations", "CC-200"),
    ("CC-220", "Pattern shop", "CC-200"),
    ("CC-300", "Commercial", "CC-100"),
    ("CC-310", "Field sales", "CC-300"),
    ("CC-320", "Customer support", "CC-300"),
    ("CC-400", "Corporate", "CC-100"),
    ("CC-410", "Finance", "CC-400"),
    ("CC-470", "Plant engineering", "CC-990"),
]
LEAF = ["CC-210", "CC-220", "CC-310", "CC-320", "CC-410", "CC-470"]


def _build():
    rng = random.Random(1230)
    people = [f"E{1001 + i}" for i in range(36)]
    hr = [
        {"Emp #": e, "Cost Ctr": LEAF[i % 6], "Legacy CC": f"OLD-{i % 4 + 1:02d}",
         "Country": ["US", "DE", "GB"][i % 3]}
        for i, e in enumerate(people)
    ]
    org = [{"CC Code": c, "CC Name": n, "Rolls Up To": p} for c, n, p in COST_CENTRES]
    start = date(2026, 11, 2)
    travel, card, expense = [], [], []

    def money(low, high):
        return round(rng.uniform(low, high), 2)

    def cur(e):
        return ["USD", "EUR", "GBP"][(int(e[1:]) - 1001) % 3]

    def charge(e, day, merchant, mcc, amount, ticket=""):
        card.append({"Txn Ref": f"T{50001 + len(card)}", "Employee ID": e,
                     "Trans Date": day.isoformat(),
                     "Post Date": (day + timedelta(days=rng.randint(1, 3))).isoformat(),
                     "Merchant": merchant, "Merchant Category": mcc,
                     "Billing Amt": f"{amount:.2f}", "Ticket Ref": ticket, "Ccy": cur(e)})

    for i in range(60):
        e, day = rng.choice(people), start + timedelta(days=rng.randrange(40))
        kind = ["Air", "Air", "Hotel", "Rail"][i % 4]
        total = money(180, 900) if kind == "Air" else money(60, 420)
        ticket = f"TK{700100 + i}"
        travel.append({"PNR / Ticket": ticket, "Emp #": e, "Trvl Dt": day.isoformat(),
                       "Type": kind,
                       "Vendor": {"Air": "Northline Air", "Hotel": "Quay Hotel", "Rail": "Metro Rail"}[kind],
                       "Base Fare": f"{round(total * 0.82, 2):.2f}", "Fare Total": f"{total:.2f}",
                       "Curr": cur(e)})
        if kind == "Air":
            charge(e, day, "Northline Air", "Airlines", total, ticket)
    for _ in range(50):
        e, day = rng.choice(people), start + timedelta(days=rng.randrange(40))
        merchant, mcc = rng.choice([("Dockside Grill", "Restaurants"), ("City Cabs", "Taxi"),
                                    ("Office Depot Co", "Supplies")])
        charge(e, day, merchant, mcc, money(12, 140))
    for i in range(30):
        e, day = rng.choice(people), start + timedelta(days=rng.randrange(40))
        amount = money(10, 120)
        expense.append({"Claim No": f"X{9001 + i}", "Staff No": e, "Expense Date": day.isoformat(),
                        "Expense Type": rng.choice(["Meals", "Taxi", "Supplies"]),
                        "Claimed Amount": f"{amount:.2f}",
                        "Reimbursed Amount": f"{0 if i % 5 == 0 else amount:.2f}",
                        "Currency": cur(e)})
    for c in [c for c in card if c["Merchant Category"] == "Restaurants"][:3]:
        expense.append({"Claim No": f"X{9001 + len(expense)}", "Staff No": c["Employee ID"],
                        "Expense Date": c["Trans Date"], "Expense Type": "Meals",
                        "Claimed Amount": c["Billing Amt"], "Reimbursed Amount": c["Billing Amt"],
                        "Currency": c["Ccy"]})

    stated = {
        "travel": (len(travel), round(sum(float(r["Fare Total"]) for r in travel), 2)),
        "card": (len(card), round(sum(float(r["Billing Amt"]) for r in card), 2)),
        "expense": (len(expense), round(sum(float(r["Claimed Amount"]) for r in expense), 2)),
    }
    expense[4]["Currency"] = expense[5]["Currency"] = "EURO"
    expense[4]["Staff No"], expense[5]["Staff No"] = "E1002", "E1005"
    travel.insert(12, dict(travel[11]))
    return {"hr": hr, "org": org, "travel": travel, "card": card, "expense": expense}, stated


FEEDS, STATED = _build()

FEED_NAMES = {"hr": "HR export", "org": "Cost centres", "travel": "Travel agency bookings",
              "card": "Corporate card", "expense": "Expense claims"}

TARGETS = {
    "hr": {"employee_id": ["emp #", "employee id"], "cost_centre": ["cost ctr", "cost centre", "legacy cc"],
           "country": ["country"]},
    "org": {"cost_centre": ["cc code"], "name": ["cc name"], "parent": ["rolls up to", "parent"]},
    "travel": {"booking_id": ["pnr / ticket", "ticket"], "employee_id": ["emp #"],
               "spend_date": ["trvl dt", "travel date"], "category": ["type"], "vendor": ["vendor"],
               "amount": ["fare total", "base fare", "amount"], "currency": ["curr"]},
    "card": {"txn_id": ["txn ref"], "employee_id": ["employee id"],
             "spend_date": ["trans date", "post date"], "vendor": ["merchant"],
             "category": ["merchant category"], "amount": ["billing amt"], "ticket": ["ticket ref"],
             "currency": ["ccy"]},
    "expense": {"claim_id": ["claim no"], "employee_id": ["staff no"], "spend_date": ["expense date"],
                "category": ["expense type"], "amount": ["claimed amount", "reimbursed amount"],
                "currency": ["currency"]},
}

SUGGESTED_MAPPING = {
    "hr.Cost Ctr": "cost_centre", "hr.Legacy CC": "ignore",
    "travel.Fare Total": "amount", "travel.Base Fare": "ignore",
    "card.Trans Date": "spend_date", "card.Post Date": "ignore",
    "expense.Claimed Amount": "amount", "expense.Reimbursed Amount": "ignore",
}

FIXES = [
    {"id": "duplicate", "feed": "travel", "title": "One ticket arrived twice",
     "question": "Ticket TK700111 is on two identical rows. The agency's control total counts it once.",
     "choices": {"drop": "Keep one row, tell the agency", "keep": "Keep both rows"},
     "suggested": "drop"},
    {"id": "currency", "feed": "expense", "title": "A currency code we do not know",
     "question": "Two claims say EURO. The contract says ISO codes (EUR).",
     "choices": {"map": "Read EURO as EUR, record the rule", "keep": "Leave as sent"},
     "suggested": "map"},
    {"id": "orphan", "feed": "org", "title": "A cost centre reports to nothing",
     "question": "Plant engineering (CC-470) rolls up to CC-990, which is not in the file.",
     "choices": {"CC-200": "Put it under Castings (their finance lead said so)",
                 "CC-400": "Put it under Corporate", "keep": "Leave as sent"},
     "suggested": "CC-200"},
]

DELIVERIES = {
    "normal": "A normal file set",
    "short": "Travel file with half its rows",
    "late": "Card file 9 hours late",
    "renamed": "Expense column renamed",
}
