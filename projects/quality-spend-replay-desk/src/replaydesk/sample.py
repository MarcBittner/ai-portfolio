"""Eight invented weeks of changes in four product areas, drawn from a fixed seed. The defects are written by hand."""
import csv
import io
import random

from .records import COLUMNS

PER_AREA = 45
# area: (prefix, review, pipeline, reruns, share of tests a change touches, manual round, wait for release)
SHAPES = {
    "Direct buying": ("DIR", 26, 3.0, 1, 0.45, 5, 12),
    "Indirect buying": ("IND", 6, 5.5, 2, 0.2, 4, 10),
    "Invoices and payments": ("INV", 16, 3.5, 1, 0.5, 14, 16),
    "Supplier network": ("SUP", 9, 2.5, 1, 0.4, 3, 44),
}
# area: (defect, found by, author, risk, repair hours, note)
DEFECTS = {
    "Direct buying": [
        ("major", "customer", "ai", "high", 30, "Order sync failed because the plant field was renamed in the planning service"),
        ("minor", "customer", "person", "low", 6, "Export button did nothing in the forecast view"),
        ("minor", "customer", "ai", "low", 5, "Part list was slow with 4,000 lines"),
        ("minor", "review", "ai", "low", 2, "Dropdown lost its selection after a filter"),
        ("minor", "review", "ai", "low", 2, "Page title was wrong after a language change"),
        ("major", "review", "person", "high", 4, "Reorder amount was rounded down for small packs"),
    ],
    "Indirect buying": [
        ("major", "customer", "ai", "high", 26, "Basket total ignored the contract discount"),
        ("minor", "customer", "ai", "low", 7, "Approve button was hidden on small screens"),
        ("minor", "customer", "person", "low", 4, "Search timed out for long item names"),
        ("major", "review", "ai", "low", 3, "New role gave requesters permission to approve their own order"),
        ("minor", "manual", "ai", "low", 2, "Form kept an old address after an edit"),
        ("minor", "manual", "person", "low", 2, "Page jumped to the top after each click"),
    ],
    "Invoices and payments": [
        ("major", "customer", "ai", "high", 64, "VAT was added twice on credit notes"),
        ("major", "customer", "ai", "low", 48, "Exchange rate of the wrong day was used for euro invoices"),
        ("major", "customer", "person", "high", 40, "Rounding left one cent open on split payments"),
        ("major", "customer", "ai", "low", 55, "A supplier was paid twice for one order"),
        ("major", "customer", "ai", "high", 38, "An approver saw the total of another company"),
        ("major", "customer", "ai", "high", 36, "Bank file was refused because a payload field is missing"),
        ("minor", "customer", "person", "low", 6, "Invoice page showed the old status after approval"),
        ("major", "review", "ai", "low", 5, "Tax code was dropped for services from abroad"),
        ("major", "review", "ai", "low", 4, "Discount was taken after the due date had passed"),
        ("major", "manual", "ai", "high", 6, "Payment run used the gross amount for net terms"),
        ("minor", "manual", "person", "low", 2, "Print layout cut off the last invoice line"),
    ],
    "Supplier network": [
        ("major", "customer", "ai", "high", 34, "Supplier updates stopped after an API version change in onboarding"),
        ("major", "customer", "ai", "high", 28, "Catalogue load stopped: the receiving side expected a list and got one value"),
        ("major", "customer", "person", "high", 22, "Bank detail check failed on an unknown field from the registry"),
        ("minor", "customer", "ai", "low", 5, "Message form lost its text after a reload"),
        ("minor", "review", "ai", "low", 2, "Button text overlapped the logo"),
        ("minor", "manual", "person", "low", 2, "Dropdown for countries was not sorted"),
    ],
}


def spread(rnd: random.Random, middle: float) -> float:
    return round(middle * rnd.uniform(0.5, 1.5), 1)


def build() -> str:
    out = io.StringIO()
    w = csv.writer(out, lineterminator="\n")
    w.writerow(COLUMNS)
    for area, (prefix, review, ci, reruns, share, manual, wait) in SHAPES.items():
        rnd = random.Random(prefix)
        slots = sorted(rnd.sample(range(PER_AREA), len(DEFECTS[area])))
        rows = dict(zip(slots, rnd.sample(DEFECTS[area], len(slots)), strict=True))
        for i in range(PER_AREA):
            defect, found, author, risk, repair, note = rows.get(i) or (
                "none", "", "ai" if rnd.random() < 0.6 else "person", "low" if rnd.random() < 0.65 else "high", "", "")
            w.writerow([f"{prefix}-{101 + i}", area, author, risk, spread(rnd, review), spread(rnd, ci), max(0, reruns + rnd.choice([-1, 0, 0, 1])),
                        round(share * rnd.uniform(0.6, 1.4), 2), spread(rnd, manual), spread(rnd, wait), defect, found, repair, "", note])
    return out.getvalue()


BUDGET, CATCH = 30, 70
LIMITS = {"Direct buying": 1, "Indirect buying": 1, "Invoices and payments": 3, "Supplier network": 1}
