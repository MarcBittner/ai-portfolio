"""Writes the questions and their right answers, before any search code exists.

Amounts are added up here in plain Python from the generator's own rows, not by a database query.
Wording answers are written by hand. Run: python scripts/make_expected.py
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from helperpick import bill  # noqa: E402

ROWS = bill.rows()


def total(field="BilledCost", **want):
    picked = [r for r in ROWS if all(test(r[key]) if callable(test) else r[key] == test for key, test in want.items())]
    return round(sum(r[field] for r in picked), 2)


def month(m):
    return f"2026-{m:02d}-01"


def in_month(m):
    return lambda start: start.startswith(f"2026-{m:02d}")


def owed(months):
    """What the agreed 12 percent would have left on the bill, taken from what was billed."""
    mine = {"ServiceName": "SQL Database", "PublisherName": bill.PLATFORM, "ChargeCategory": "Usage", "ChargePeriodStart": lambda s: s[:7] in months}
    return round(total("BilledCost", **mine) - total("ListCost", **mine) * 0.88, 2)


def yes_no(word):
    return [r"^\W*" + word + r"\b"]


def value(*patterns):
    return {"patterns": list(patterns)}


def amount(number, word=None):
    return {"amount": number, "patterns": yes_no(word) if word else []}


NONE = {"none": True}

# (id, group, question, expected, places that hold it)
QUESTIONS = [
    ("C1", "contracts", "What discount on managed database services applies from July 2026?", value(r"\b12\s*(%|percent)"), ["AM2-2"]),
    ("C2", "contracts", "What discount on managed database services applied in May 2026?", value(r"\b8\s*(%|percent)"), ["RA-5"]),
    ("C3", "contracts", "What will the managed database discount be from January 2027?", value(r"\b15\s*(%|percent)"), ["AM3-3"]),
    ("C4", "contracts", "Does the database discount cover marketplace purchases?", value(*yes_no("no")), ["RA-8", "AM2-4", "PS-7"]),
    ("C5", "contracts", "How many days do we have to dispute an invoice?", value(r"\b60\b"), ["RA-15"]),
    ("C6", "contracts", "How many days do we have to pay an invoice dated August 2026?", value(r"\b45\b"), ["AM2-5"]),
    ("C7", "contracts", "How much notice must we give to stop the agreement renewing by itself?", value(r"\b90\s*days"), ["RA-4"]),
    ("C8", "contracts", "What storage discount applies from April 2026?", value(r"\b7\s*(%|percent)"), ["AM1-2"]),
    ("C9", "contracts", "How fast must a critical problem be answered?", value(r"\b(1|one)\s*hour"), ["SP-4"]),
    ("C10", "contracts", "How long are daily backups kept?", value(r"\b35\s*days"), ["BK-3"]),
    ("C11", "contracts", "Within how many hours must a security breach be reported to us?", value(r"\b72\b"), ["DA-5"]),
    ("C12", "contracts", "On what date does the report hosting service end?", value(r"30(th)? sep(tember)?,? 2026|sep(tember)? 30(th)?,? 2026|2026-09-30"), ["TL-2"]),
    ("C13", "contracts", "What is the monthly support fee under our plan?", value(r"\b900(\.00)?\b"), ["SP-2"]),
    ("C14", "contracts", "How much uptime is promised for the managed database?", NONE, []),
    ("C15", "contracts", "What fee do we pay to move our data to another provider when we leave?", NONE, []),
    ("C16", "contracts", "What fee applies if we cancel the virtual machine commitment early?", value(r"\b12\s*(%|percent)"), ["AM1-6"]),

    ("F1", "finance", "What was billed for storage on the May 2026 invoice?",
     amount(total(BillingPeriodStart=month(5), ServiceName="Storage")), ["INV-05"]),
    ("F2", "finance", "What was the total of the March 2026 invoice?", amount(total(BillingPeriodStart=month(3))), ["INV-03"]),
    ("F3", "finance", "How much tax was on the June 2026 invoice?",
     amount(total(BillingPeriodStart=month(6), ChargeCategory="Tax")), ["INV-06"]),
    ("F4", "finance", "What were we billed for the one-year virtual machine commitment?",
     amount(total(ChargeDescription="One-year commitment for virtual machines")), ["INV-03"]),
    ("F5", "finance", "How much was billed for the support plan on the November 2026 invoice?",
     amount(total(BillingPeriodStart=month(11), ServiceName="Support", ChargeCategory="Purchase")), ["INV-11"]),
    ("F6", "finance", "What was billed for SQL Database on the August 2026 invoice, without marketplace purchases?",
     amount(total(BillingPeriodStart=month(8), ServiceName="SQL Database", PublisherName=bill.PLATFORM)), ["INV-08"]),
    ("F7", "finance", "How much were we billed for storage in the whole of 2026, corrections included?",
     amount(total(ServiceName="Storage")), ["rows"]),
    ("F8", "finance", "What did our virtual machine use in March 2026 cost, with the commitment spread over the months it covers?",
     amount(total("EffectiveCost", ServiceName="Virtual Machines", ChargeCategory="Usage", ChargePeriodStart=in_month(3))), ["rows"]),
    ("F9", "finance", "What did storage used in August 2026 cost, counting the correction made later?",
     amount(total(ServiceName="Storage", ChargePeriodStart=in_month(8))), ["rows"]),
    ("F10", "finance", "How much was billed to the account warehouse-prod in 2026, all lines on that account?",
     amount(total(SubAccountName="warehouse-prod")), ["rows"]),
    ("F11", "finance", "How much did we get in credits in 2026?", amount(-total(ChargeCategory="Credit")), ["INV-05", "INV-07"]),
    ("F12", "finance", "How much did we pay for marketplace purchases in 2026?", amount(total(PublisherName=bill.SELLER)), ["rows"]),
    ("F13", "finance", "How much higher was the March 2026 invoice than the February 2026 invoice?",
     amount(round(total(BillingPeriodStart=month(3)) - total(BillingPeriodStart=month(2)), 2)), ["INV-03", "INV-02"]),
    ("F14", "finance", "What was the total of all twelve invoices of 2026?", amount(total()), ["rows"]),
    ("F15", "finance", "How much did we pay for cloud services in 2025?", NONE, []),
    ("F16", "finance", "How much will the January 2027 invoice be?", NONE, []),

    ("B1", "both", "Since July, did we get the database discount we agreed to?",
     amount(owed({f"2026-{m:02d}" for m in range(7, 13)}), "no"), ["AM2-2", "rows"]),
    ("B2", "both", "Did we get the database discount we agreed to on the May 2026 invoice?", value(*yes_no("yes")), ["RA-5", "INV-05"]),
    ("B3", "both", "Was the database discount on the October 2026 invoice the agreed one?", value(*yes_no("yes")), ["AM2-2", "INV-10"]),
    ("B4", "both", "Was the database discount on the August 2026 invoice the agreed one?", value(*yes_no("no")), ["AM2-2", "INV-08"]),
    ("B5", "both", "How much too much were we billed for the database on the July 2026 invoice?",
     amount(owed({"2026-07"})), ["AM2-2", "INV-07"]),
    ("B6", "both", "Did the May 2026 invoice give the storage discount we agreed to?", value(*yes_no("yes")), ["AM1-2", "INV-05"]),
    ("B7", "both", "The June 2026 marketplace database add-on got no discount. Is that what the contract says should happen?", value(*yes_no("yes")), ["RA-8", "INV-06"]),
    ("B8", "both", "Were we charged for report hosting after it ended, and how much?",
     amount(total(ServiceName="Report Hosting", ChargePeriodStart=lambda s: s >= "2026-10"), "yes"), ["TL-2", "INV-10"]),
    ("B9", "both", "Was the support fee billed at the agreed amount in every month of 2026? If not, how much too much?",
     amount(total(ServiceName="Support", ChargeCategory="Purchase") - 12 * 900, "no"), ["SP-2", "INV-11"]),
    ("B10", "both", "Did the April 2026 invoice give the virtual machine discount we agreed to?", value(*yes_no("yes")), ["RA-7", "INV-04"]),
    ("B11", "both", "Did we get the database uptime we were promised in 2026?", NONE, []),
    ("B12", "both", "Was the database restore in June 2026 finished within the promised time?", NONE, []),
    ("B13", "both", "Did the Reseller send us a written notice before the higher support charge in November 2026?", NONE, []),
    ("B14", "both", "Was the virtual machine commitment billed only once, as agreed, and how much was it?",
     amount(total(ChargeDescription="One-year commitment for virtual machines"), "yes"), ["AM1-4", "INV-03"]),
    ("B15", "both", "Did the February 2026 invoice give the storage discount we agreed to?", value(*yes_no("yes")), ["RA-6", "INV-02"]),
    ("B16", "both", "How many invoices of 2026 used a lower database discount than we had agreed?",
     value(r"\b(3|three)\b"), ["AM2-2", "INV-07", "INV-08", "INV-09"]),
]

# What the page shows as the right answer where it is words; amounts and yes or no are shown from the fields above.
SAY = {"B1": "No: we were billed 305.84 US dollars too much", "C1": "12 percent", "C2": "8 percent", "C3": "15 percent", "C4": "No", "C5": "60 days", "C6": "45 days", "C7": "90 days", "C8": "7 percent",
       "C9": "Within 1 hour", "C10": "35 days", "C11": "72 hours", "C12": "30 September 2026", "C13": "900 US dollars", "C16": "12 percent of the unused value",
       "B16": "3 invoices"}

MENU = ["B1", "C1", "C5", "F1", "F7", "F8", "B8", "B11"]


def main():
    data = ROOT / "src" / "helperpick" / "data"
    data.mkdir(exist_ok=True)
    questions = {"menu": MENU, "questions": [{"id": i, "group": g, "text": q} for i, g, q, _, _ in QUESTIONS]}
    expected = {i: {**e, **({"say": SAY[i]} if i in SAY else {}), "places": p} for i, _, _, e, p in QUESTIONS}
    (data / "questions.json").write_text(json.dumps(questions, indent=1) + "\n")
    (data / "expected.json").write_text(json.dumps(expected, indent=1) + "\n")


if __name__ == "__main__":
    main()
