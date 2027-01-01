"""Writes the invented requests. People decided them by a policy that the ask only half describes."""
import random
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))
from asklaunch.requests import add_facts, clean, write_csv

DATA = Path(__file__).parents[1] / "src" / "asklaunch" / "data"
FIRST = ["Alder", "Birch", "Cedar", "Dover", "Elm", "Fjord", "Gable", "Harbor", "Iris", "Juniper", "Kestrel", "Linden", "Maple", "Nettle", "Orchard", "Pine"]
SECOND = ["Dental", "Logistics", "Books", "Foods", "Studio", "Cycles", "Supply", "Bakery"]


def policy(r: dict) -> str:
    if r["days_since_delivery"] > 90:
        return "refuse"
    if r["item"] == "gift card":
        return "manager"
    if r["plan"] == "enterprise":
        return "account_manager"
    if r["amount"] > 500:
        return "manager"
    last = r["days_since_last_credit"]
    if last is not None and last <= 30:
        return "review"
    if r["amount"] <= 100 and r["unpaid_invoices"] == 0:
        return "approve"
    return "review"


def main() -> None:
    rng = random.Random(415)
    customers = [{"customer": f"{a} {b}", "customer_months": rng.choice([2, 5, 9, 14, 20, 31, 48]),
                  "plan": rng.choices(["starter", "team", "enterprise"], [5, 5, 2])[0],
                  "unpaid_invoices": rng.choices([0, 1, 2], [7, 2, 1])[0]} for a in FIRST for b in SECOND]
    start, rows = date(2026, 10, 5), []
    for i in range(134):
        new = i >= 120
        asked = start + timedelta(days=i * 56 // 120)
        again = rows and rng.random() < 0.13
        c = rng.choice(customers)
        if again:
            name = rng.choice(rows[-30:])["customer"]
            c = next(x for x in customers if x["customer"] == name)
        same = [r for r in rows if r["customer"] == c["customer"]]
        age = rng.choices([rng.randint(3, 50), rng.randint(55, 130)], [5, 1])[0]
        if c["plan"] == "enterprise" and not new:
            age = min(age, 50)  # so that the new week brings a case the past never had
        ordered = asked - timedelta(days=age)
        item = rng.choices(["software", "hardware", "shipping", "gift card"], [6, 4, 3, 1.2])[0]
        amount = rng.choice([12, 18, 25, 35, 40, 48, 60, 75, 90, 95, 120, 150, 180, 240, 320, 450, 640, 900, 1250, 1800])
        row = {"id": f"CR-{1001 + i}", "requested_on": asked.isoformat(), **c, "order_id": f"SO-{rng.randint(4000, 8999)}",
               "item": item, "ordered_on": ordered.isoformat(),
               "delivered_on": (ordered + timedelta(days=min(age, rng.randint(1, 9)))).isoformat(), "amount": amount}
        if same and rng.random() < 0.4:
            row |= {k: same[-1][k] for k in ("order_id", "item", "ordered_on", "delivered_on")}
        if i == 126:
            big = next(x for x in customers if x["plan"] == "enterprise" and x["customer"] not in
                       {r["customer"] for r in rows})
            row |= big | {"order_id": "SO-3120", "amount": 180, "item": "hardware",
                          "ordered_on": (asked - timedelta(days=118)).isoformat(),
                          "delivered_on": (asked - timedelta(days=112)).isoformat()}
        row = add_facts(clean(row), rows)
        row["decided"] = "" if new else policy(row)
        rows.append(row)
    for i, slip in ((37, "approve"), (88, "manager")):  # people are not consistent either
        rows[i]["decided"] = slip
    (DATA / "past_requests.csv").write_text(write_csv(rows[:120]))
    (DATA / "next_requests.csv").write_text(write_csv(rows[120:]))


main()
