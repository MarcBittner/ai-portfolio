"""Made-up nightly files of a made-up lender, built from a seed."""

import csv
import io
import random

MONDAY, TUESDAY = "2026-12-28", "2026-12-29"
LATE_FEE = 4000

AGREED = {
    "loans": ["loan_id", "status", "owed_before", "paid_out_today", "written_off_today",
              "principal_owed", "amount_due", "days_unpaid"],
    "payments": ["payment_id", "loan_id", "posted_on", "amount", "principal", "interest", "late_fee"],
    "applications": ["application_id", "status", "paper_missing"],
    "deposits": ["deposit_id", "posted_on", "amount"],
}


def read_csv(text):
    reader = csv.DictReader(io.StringIO(text))
    return list(reader.fieldnames), list(reader)


def write_csv(header, rows):
    out = io.StringIO()
    writer = csv.DictWriter(out, header, lineterminator="\n", extrasaction="ignore")
    writer.writeheader()
    writer.writerows(rows)
    return out.getvalue()


def dollars(cents):
    sign = "-" if cents < 0 else ""
    return f"{sign}{abs(cents) // 100}.{abs(cents) % 100:02d}"


def _night(rng, loans, day, fee_payers, serial):
    """One night's loan and payment rows; `loans` carries balances over and is updated."""
    for loan in loans:
        loan.update(owed_before=loan["principal_owed"], paid_out_today=0, written_off_today=0,
                    amount_due=0, days_unpaid=0)
    for _ in range(rng.randint(2, 5)):
        amount = rng.randrange(5_000, 40_000) * 100
        loans.append({"loan_id": f"{len(loans) + 101:06d}", "status": "active", "owed_before": 0,
                      "paid_out_today": amount, "written_off_today": 0, "principal_owed": amount,
                      "amount_due": 0, "days_unpaid": 0})
    active = [x for x in loans if x["status"] == "active" and x["paid_out_today"] == 0]
    rng.shuffle(active)
    gone = active.pop()
    gone.update(status="written_off", written_off_today=gone["owed_before"], principal_owed=0)

    groups = [("fee", fee_payers), ("paid", rng.randint(85, 95)), ("late", rng.randint(12, 17)),
              ("partial", rng.randint(4, 7)), ("missed", rng.randint(6, 10))]
    payments = []
    start = 0
    for kind, size in groups:
        for loan in active[start:start + size]:
            principal = rng.randrange(8_000, 60_000)
            interest = rng.randrange(1_500, 9_000)
            due = principal + interest
            if kind == "fee":
                # every third fee payer is more than 30 days late
                loan["days_unpaid"] = rng.randint(31, 60) if len(payments) % 3 == 0 else rng.randint(1, 30)
                due += LATE_FEE
            elif kind == "late":
                loan["days_unpaid"] = rng.randint(1, 75)
                due += LATE_FEE
            elif kind == "partial":
                loan["days_unpaid"] = rng.randint(1, 20)
            loan["amount_due"] = due
            if kind in ("late", "missed"):
                continue
            if kind == "partial":
                principal //= 2
            fee = LATE_FEE if kind == "fee" else 0
            serial += 1
            payments.append({"payment_id": f"P{serial:07d}", "loan_id": loan["loan_id"], "posted_on": day,
                             "amount": principal + interest + fee, "principal": principal,
                             "interest": interest, "late_fee": fee})
            loan["principal_owed"] -= principal
        start += size
    rng.shuffle(payments)
    return payments, serial


def _applications(rng, apps, new):
    for app in apps:
        if app["status"] == "waiting" and rng.random() < 0.3:
            app.update(status=rng.choice(["approved", "declined"]), paper_missing="")
    for _ in range(new):
        status = rng.choice(["waiting", "waiting", "approved", "declined", "withdrawn"])
        paper = rng.choice(["", "", "bank statement", "tax return", "photo ID"]) if status == "waiting" else ""
        apps.append({"application_id": f"A{len(apps) + 5001}", "status": status, "paper_missing": paper})


def _files(loans, payments, apps, day, rng):
    money = ["owed_before", "paid_out_today", "written_off_today", "principal_owed", "amount_due"]
    total = sum(p["amount"] for p in payments)
    cuts = sorted(rng.sample(range(1, total), 5))
    deposits = [{"deposit_id": f"D{day[-2:]}{i}", "posted_on": day, "amount": dollars(b - a)}
                for i, (a, b) in enumerate(zip([0, *cuts], [*cuts, total]), 1)]
    rows = {
        "loans": [{**x, **{c: dollars(x[c]) for c in money}} for x in loans],
        "payments": [{**p, **{c: dollars(p[c]) for c in ("amount", "principal", "interest", "late_fee")}}
                     for p in payments],
        "applications": apps,
        "deposits": deposits,
    }
    return {name: write_csv(AGREED[name], rows[name]) for name in AGREED}


def two_nights(seed=0, fee_payers=31):
    """Monday night's files and Tuesday night's, both as agreed."""
    rng = random.Random(seed)
    loans = [{"loan_id": f"{i + 101:06d}", "status": "paid_off" if i % 25 == 24 else "active",
              "principal_owed": 0 if i % 25 == 24 else rng.randrange(4_000, 60_000) * 100}
             for i in range(420)]
    apps = []
    _applications(rng, apps, 70)
    monday_payments, serial = _night(rng, loans, MONDAY, fee_payers and rng.randint(22, 28), 0)
    monday = _files(loans, monday_payments, apps, MONDAY, rng)
    _applications(rng, apps, 9)
    payments, _ = _night(rng, loans, TUESDAY, fee_payers, serial)
    return monday, _files(loans, payments, apps, TUESDAY, rng)


def vendor_rename(files):
    """What happened last night: `amount` is gone and `amount_received`, which leaves the late fee out, came."""
    header, rows = read_csv(files["payments"])
    header = ["amount_received" if c == "amount" else c for c in header]
    for row in rows:
        paid = cents(row.pop("amount")) - cents(row["late_fee"])
        row["amount_received"] = dollars(paid)
    return {**files, "payments": write_csv(header, rows)}


def cents(text):
    whole, _, part = text.lstrip("-").partition(".")
    value = int(whole) * 100 + int(part.ljust(2, "0") or 0)
    return -value if text.startswith("-") else value
