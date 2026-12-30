"""Made-up private-market documents in the layouts of three made-up administrators."""
import random

MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]
ADMINS = {"A": "Northwind Fund Services", "B": "Bluegate Administration", "C": "Kestrel Back Office"}
TITLES = {"call": "Capital call notice", "nav": "Capital account statement", "k1": "Schedule K-1 summary"}
FIELDS = {
    "call": [("amount_due", "Amount due", "money"), ("due_date", "Due date", "date"), ("unfunded", "Unfunded after call", "money")],
    "nav": [("ending_nav", "Ending NAV", "money"), ("contributions", "Contributions", "money"), ("distributions", "Distributions", "money")],
    "k1": [("ordinary_income", "Ordinary income", "money"), ("capital_gain", "Long-term capital gain", "money"), ("cash_paid", "Cash distributed", "money")],
}

LAYOUTS = {
    ("call", "A"): ["Notice date: {d0}", "Commitment: {commit}", "Total call across all partners: {total}", "Amount due: {amount_due}", "Due date: {due_date}", "Unfunded commitment after this call: {unfunded}"],
    ("call", "B"): ["Dated {d0}", "Your commitment {commit}", "Fund-wide drawdown {total}", "Your share of this drawdown {amount_due}", "Payable on {due_date}", "Remaining commitment {unfunded}"],
    ("call", "C"): ["Issued {d0}", "Subscribed capital {commit}", "Still open to be drawn once paid {unfunded}", "Aggregate request {total}", "Please remit {amount_due}", "Funds must arrive by {due_date}"],
    ("nav", "A"): ["Period ended {d0}", "Beginning NAV {begin}", "Contributions {contributions}", "Distributions {distributions}", "Management fees {fees}", "Ending NAV {ending_nav}"],
    ("nav", "B"): ["As of {d0}", "Opening balance {begin}", "Capital paid in {contributions}", "Capital returned {distributions}", "Fees charged {fees}", "Closing balance {ending_nav}"],
    ("nav", "C"): ["Quarter to {d0}", "Your interest is now worth {ending_nav}", "It was worth {begin}", "Money you sent us {contributions}", "Costs we took {fees}", "Money we sent you {distributions}"],
    ("k1", "A"): ["Tax year ending {d0}", "Ordinary business income {ordinary_income}", "Net long-term capital gain {capital_gain}", "Deductions {fees}", "Distributions of cash {cash_paid}"],
    ("k1", "B"): ["Year closed {d0}", "Box 1 income {ordinary_income}", "Box 9a gain {capital_gain}", "Box 13 deductions {fees}", "Box 19 cash {cash_paid}"],
    ("k1", "C"): ["For the year to {d0}", "Paid out to you in cash {cash_paid}", "Expenses passed through {fees}", "Gain on assets held over a year {capital_gain}", "Earnings from operations {ordinary_income}"],
}


def money(r, low, high):
    return f"${r.randrange(low, high) * 250:,}"


def date(r):
    return f"{r.choice(MONTHS)} {r.randrange(1, 29)}, 2026"


def make(kind, admin, n, split):
    r = random.Random(f"{split}-{kind}-{admin}-{n}")
    v = {"d0": date(r), "due_date": date(r), "commit": money(r, 4000, 20000), "total": money(r, 40000, 90000),
         "amount_due": money(r, 200, 1200), "unfunded": money(r, 1200, 4000), "begin": money(r, 2000, 9000),
         "contributions": money(r, 100, 900), "distributions": money(r, 20, 700), "fees": money(r, 4, 60),
         "ending_nav": money(r, 2500, 9500), "ordinary_income": money(r, 10, 400), "capital_gain": money(r, 40, 900),
         "cash_paid": money(r, 20, 600)}
    body = [line.format(**v) for line in LAYOUTS[(kind, admin)]]
    head = [f"{TITLES[kind]} · {ADMINS[admin]}", f"Example Fund {r.choice(['II', 'III', 'IV', 'V'])} (made up)"]
    return {"id": f"{split}-{kind}-{admin}{n}", "kind": kind, "admin": admin, "text": "\n".join(head + body),
            "truth": {f: v[f] for f, _, _ in FIELDS[kind]}}


def batch(split, admins, per):
    return [make(k, a, n, split) for a in admins for k in FIELDS for n in range(per)]
