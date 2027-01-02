"""Writes the invented loan book: data/loan_month.csv, data/property.csv, data/borrower.csv."""

import csv
import random
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "data"
COUNTIES = ["Ashby", "Birchfield", "Carrow", "Dunmore", "Elkton", "Fairview"]
BRANCHES = ["Main Street", "Riverside", "Hillcrest", "Depot Square"]
MONTHS = ["2026-01-31", "2026-02-28", "2026-03-31", "2026-04-30", "2026-05-31", "2026-06-30",
          "2026-07-31", "2026-08-31", "2026-09-30", "2026-10-31", "2026-11-30", "2026-12-31"]


def build(seed: int = 57):
    rng = random.Random(seed)
    loans = []
    for n in range(1, 421):
        multi = n % 7 == 0
        county = rng.choice(COUNTIES)
        balance = rng.randrange(60_000, 520_000) * 100 + rng.randrange(100)
        others = []
        if multi:
            count = rng.choice([1, 1, 2, 3])
            others = rng.sample([c for c in COUNTIES if c != county], count)
            # Some loans have two properties in the same county.
            if rng.random() < 0.3:
                others[0] = county
            # Large commercial loans are the ones that take several properties as security.
            balance = rng.randrange(400_000, 1_900_000) * 100 + rng.randrange(100)
        late_from = None
        nonaccrual = False
        if rng.random() < (0.012 if multi else 0.022):
            late_from = rng.randrange(0, 12)
            nonaccrual = rng.random() < 0.25
        loans.append({"id": f"L-{n:04d}", "branch": rng.choice(BRANCHES), "county": county,
                      "others": others, "balance": balance, "late_from": late_from, "nonaccrual": nonaccrual})
    return loans


def write(loans):
    rng = random.Random(11)
    DATA.mkdir(exist_ok=True)
    with (DATA / "loan_month.csv").open("w", newline="") as f:
        out = csv.writer(f, lineterminator="\n")
        out.writerow(["loan_month_id", "loan_id", "month_end", "branch", "balance_cents", "days_late", "nonaccrual"])
        for loan in loans:
            balance = loan["balance"]
            for i, month in enumerate(MONTHS):
                days, stopped = 0, False
                if loan["late_from"] is not None and i >= loan["late_from"]:
                    days = 30 * (i - loan["late_from"] + 1)
                    stopped = loan["nonaccrual"] and days >= 60
                else:
                    if rng.random() < 0.03:
                        days = rng.randrange(1, 29)
                    balance -= int(balance * 0.004)
                out.writerow([f"{loan['id']}/{month}", loan["id"], month, loan["branch"], balance, days,
                              "true" if stopped else "false"])
    with (DATA / "property.csv").open("w", newline="") as f:
        out = csv.writer(f, lineterminator="\n")
        out.writerow(["property_id", "loan_id", "county", "is_main"])
        n = 0
        for loan in loans:
            for i, county in enumerate([loan["county"], *loan["others"]]):
                n += 1
                out.writerow([f"P-{n:04d}", loan["id"], county, "true" if i == 0 else "false"])
    with (DATA / "borrower.csv").open("w", newline="") as f:
        out = csv.writer(f, lineterminator="\n")
        out.writerow(["loan_id", "borrower_name", "borrower_address"])
        for i, loan in enumerate(loans, 1):
            out.writerow([loan["id"], f"Invented Borrower {i:04d}", f"{i} Madeup Road"])


if __name__ == "__main__":
    write(build())
