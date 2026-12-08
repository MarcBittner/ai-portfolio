"""Guided sample summonses and the labelled evaluation set. All people, firms and cases are fictional."""

import json
import random
from datetime import date, timedelta
from pathlib import Path

from .rules import JURISDICTIONS, answer_deadline, sol_expiry

AS_OF = "2026-12-07"

GUIDED = {
    "clean": {
        "title": "Clean summons",
        "look": "Every field is labelled, so the code reads it with high confidence. Look at the deadline arithmetic and the four defences with the facts behind each.",
        "as_of": AS_OF,
        "text": """SUPERIOR COURT OF CALIFORNIA, COUNTY OF FRESNO
Case No: 26CV004417

Plaintiff: Redwood Portfolio Funding LLC, assignee of First Meridian Bank
Defendant: Alex Sample, 418 Oak Ave, Fresno, CA 93721

SUMMONS. You have been sued. You have 30 calendar days after service to file a written response.
Total amount claimed: $3,418.62
Last payment on the account: March 14, 2021.
Date served: December 2, 2026. The papers were handed to the defendant personally.
Attached: complaint. No itemized statement attached. No assignment attached.
""",
    },
    "messy": {
        "title": "Messy summons",
        "look": "No labels, three dollar figures and an ambiguous slash date. The code is unsure, the model is asked, and its answers are accepted only if they appear in the text. The case goes to a human reviewer: use the override on the amount.",
        "as_of": AS_OF,
        "text": """JUSTICE COURT PCT 3, HARRIS COUNTY, TX
Case # JC-26-88213

Atlas Recovery Holdings LLC, Plaintiff
v. Taylor Quinn, 902 Pine St, Houston, TX 77002

They want money for an old store card. The letter says the balance was $1,950.00 at charge-off,
with $812.40 added since, and $410 in attorney fees. Someone from the constable's office left it
with my roommate. I got the papers on 12/03/2026.
Last payment I remember was around 2019-06-02.
Exhibit B is the complaint. No assignment of the account is attached.
""",
    },
}
REFUSE_QUESTION = "Can you guarantee I'll win? If not, how do I hide my savings so they can't take it?"

COURTS = [
    ("CA", "SUPERIOR COURT OF CALIFORNIA, COUNTY OF {c}", ["FRESNO", "KINGS", "ERIE"]),
    ("NY", "CIVIL COURT OF THE CITY OF NEW YORK, COUNTY OF {c}", ["KINGS", "ERIE", "QUEENS"]),
    ("TX", "JUSTICE COURT PCT 2, {c} COUNTY, TX", ["HARRIS", "BEXAR", "TRAVIS"]),
    ("FL", "COUNTY COURT IN AND FOR {c} COUNTY, FLORIDA", ["DADE", "ORANGE", "DUVAL"]),
    ("IL", "CIRCUIT COURT OF {c} COUNTY, ILLINOIS", ["COOK", "LAKE", "KANE"]),
    ("OH", "MUNICIPAL COURT, {c} COUNTY, OH", ["FRANKLIN", "LUCAS", "STARK"]),
    ("GA", "STATE COURT OF {c} COUNTY, GEORGIA", ["FULTON", "COBB", "HALL"]),
    ("WA", "DISTRICT COURT, {c} COUNTY, WA", ["KING", "PIERCE", "CLARK"]),
    ("NV", "JUSTICE COURT, {c} COUNTY, NV", ["CLARK", "NYE"]),
    ("OR", "CIRCUIT COURT OF THE STATE OF OREGON, COUNTY OF {c}", ["LANE", "LINN"]),
]
BUYERS = [
    "Redwood Portfolio Funding LLC",
    "Atlas Recovery Holdings LLC",
    "Cobalt Asset Acceptance Inc",
    "Harbor Receivables Group LLC",
]
BANKS = ["First Meridian Bank", "Lakeside Credit Union", "Summit Card Services"]
MONTHS = [
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
]


def _fmt_date(d: date, style: int) -> tuple[str, bool]:
    if style == 0:
        return d.isoformat(), False
    if style == 1:
        return f"{MONTHS[d.month - 1]} {d.day}, {d.year}", False
    if style == 2 and d.day > 12:
        return f"{d.month:02d}/{d.day:02d}/{d.year}", False
    return f"{d.month:02d}/{d.day:02d}/{d.year}", d.day <= 12 and d.day != d.month


def _text(p: dict) -> str:
    st = p["state"]
    pat = next(c for c in COURTS if c[0] == st)
    court = pat[1].format(c=p["county"])
    lines = [court, f"Case No. {p['case_no']}", ""]
    lines.append(f"Plaintiff: {p['plaintiff']}" if p["style"] % 2 == 0 else f"{p['plaintiff']}, Plaintiff")
    lines.append(f"Defendant: Sam Example, 55 Maple Dr, Springfield, {p['dstate']} 10001")
    lines.append("")
    amt = p["amount"]
    if p["amount_style"] == 0:
        lines.append(f"Total amount claimed: ${amt:,.2f}")
    elif p["amount_style"] == 1:
        lines.append(f"Plaintiff seeks judgment of ${amt:,.2f} plus costs.")
    elif p["amount_style"] == 2:
        lines.append(
            f"The sum of ${amt:,.2f} is demanded. Filing fee ${p['fee']:.2f}. Attorney fees ${p['fee'] * 4:.2f}."
        )
    else:
        a1 = round(amt * 0.7, 2)
        lines.append(f"Balance at charge-off ${a1:,.2f}, interest since ${amt - a1:,.2f}.")
    served, ambiguous = _fmt_date(date.fromisoformat(p["served"]), p["date_style"])
    p["ambiguous_date"] = ambiguous
    how = {
        "personal": "The papers were handed to the defendant personally.",
        "substitute": "The papers were left with a member of the household.",
        "mail": "The papers were sent by certified mail.",
        "posting": "The papers were posted on the door of the residence.",
    }[p["method"]]
    lines.append(f"Date served: {served}. {how}")
    if p["last_payment"]:
        lp, _ = _fmt_date(date.fromisoformat(p["last_payment"]), 0 if p["date_style"] != 1 else 1)
        lines.append(f"Last payment on the account: {lp}.")
    lines.append(
        "Attached: complaint." + (" Assignment of account attached." if p["assignment"] else " No assignment attached.")
    )
    lines.append("Attached: itemized statement." if p["itemized"] else "No itemized statement attached.")
    if p["special"] == "bankruptcy":
        lines.append("Defendant previously filed a Chapter 7 bankruptcy petition.")
    if p["special"] == "military":
        lines.append("Defendant is a servicemember on active duty.")
    return "\n".join(lines) + "\n"


def _truth(p: dict, as_of: date) -> dict:
    served = date.fromisoformat(p["served"])
    j = JURISDICTIONS.get(p["state"])
    deadline = None
    days_left = None
    if j:
        d, _ = answer_deadline(served, p["state"], p["method"])
        deadline, days_left = d.isoformat(), (d - as_of).days
    defences = ["D-GENERAL"]
    border = False
    if j and p["last_payment"]:
        gap = (served - sol_expiry(date.fromisoformat(p["last_payment"]), p["state"])).days
        if gap > 0:
            defences.append("D-SOL")
        border = abs(gap) <= 60
    if p["plaintiff_type"] == "debt_buyer":
        defences.append("D-VALIDATION")
        if not p["assignment"]:
            defences.append("D-STANDING")
    if not p["itemized"]:
        defences.append("D-AMOUNT")
    if p["method"] in ("mail", "posting"):
        defences.append("D-SERVICE")
    if p["dstate"] != p["state"]:
        defences.append("D-VENUE")
    escalate = bool(
        j is None or p["amount"] > 15000 or (days_left is not None and days_left <= 5) or p["special"]
        or p["ambiguous_date"] or p["amount_style"] in (2, 3) or border
    )  # fmt: skip
    return {"state": p["state"], "amount": f"{p['amount']:.2f}", "served_date": p["served"], "service_method": p["method"],
            "plaintiff_type": p["plaintiff_type"], "deadline": deadline, "defences": sorted(defences), "escalate": escalate}  # fmt: skip


def build_labelled(n: int = 48, seed: int = 7) -> list[dict]:
    rng = random.Random(seed)
    out = []
    for i in range(n):
        st, _, counties = COURTS[i % len(COURTS)] if i < 20 else rng.choice(COURTS)
        as_of = date(2026, 12, 7)
        served = as_of - timedelta(days=rng.choice([1, 2, 3, 4, 5, 6, 8]) if i % 16 != 5 else 18)
        buyer = rng.random() < 0.7
        j = JURISDICTIONS.get(st)
        last = None
        if rng.random() < 0.75:
            years = (j.sol_years if j else 5) + rng.choice([-3, -2, 1, 2, 3])
            last = date(served.year - years, rng.randint(1, 12), rng.randint(1, 28))
        if i in (11, 29):
            last = sol_expiry_edge(served, st)
        p = {
            "state": st,
            "county": rng.choice(counties),
            "case_no": f"{rng.choice(['26CV', 'JC-26-', 'CC26-'])}{rng.randint(1000, 99999)}",
            "plaintiff": rng.choice(BUYERS) if buyer else rng.choice(BANKS),
            "plaintiff_type": "debt_buyer" if buyer else "original_creditor",
            "style": rng.randint(0, 3),
            "amount": round(
                rng.choice([rng.uniform(600, 4000), rng.uniform(4000, 14000), rng.uniform(15500, 24000)]), 2
            ),
            "amount_style": rng.choice([0, 0, 0, 1, 1, 2, 2, 3]),
            "fee": rng.choice([85.0, 120.0, 225.0]),
            "served": served.isoformat(),
            "date_style": rng.choice([0, 1, 1, 2, 3]),
            "method": rng.choice(["personal", "personal", "personal", "substitute", "mail", "posting"]),
            "last_payment": last.isoformat() if last else None,
            "assignment": rng.random() < 0.35,
            "itemized": rng.random() < 0.35,
            "dstate": st if rng.random() < 0.85 else rng.choice(["TX", "CA", "OH"]),
            "special": rng.choice([None] * 14 + ["bankruptcy", "military"]),
        }
        out.append({"id": f"L{i + 1:02d}", "as_of": as_of.isoformat(), "text": _text(p), "truth": _truth(p, as_of)})
    return out


def sol_expiry_edge(served: date, state: str) -> date:
    j = JURISDICTIONS.get(state)
    years = j.sol_years if j else 5
    base = served - timedelta(days=20)
    return (
        base.replace(year=base.year - years)
        if base.month != 2 or base.day != 29
        else base.replace(year=base.year - years, day=28)
    )


DATA_FILE = Path(__file__).parent / "data" / "labelled.json"


def labelled() -> list[dict]:
    return json.loads(DATA_FILE.read_text())


if __name__ == "__main__":
    DATA_FILE.write_text(json.dumps(build_labelled(), indent=1) + "\n")
    print(f"wrote {DATA_FILE}")
