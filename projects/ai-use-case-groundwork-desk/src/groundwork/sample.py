"""The invented department: eight requests, five people, five agreements."""
from functools import cache
from pathlib import Path

from .agreements import read_by_rules
from .model import Agreement, Workbook
from .sheets import from_sheets

HERE = Path(__file__).parent / "sample"
NAMES = ["Paid claims", "Medical records", "Hospital admissions", "Nursing home reports", "Member calls"]
# The plan still rests on the first agreement for medical records. Amendment 2 has arrived and nobody has read it.
OLD_RECORDS = {
    "report": {"status": "allowed", "clause": "4.1 (original agreement) Records may be used for quality measure reporting."},
    "run": {"status": "allowed", "clause": "4.2 (original agreement) Automated tools may be used to sort the records."},
    "train": {"status": "prohibited", "clause": "4.4 (original agreement) Records shall not be used to train models."},
    "hosted": {"status": "prohibited", "clause": "4.3 (original agreement) Records shall not leave the Contractor's network."},
}


@cache
def _build() -> Workbook:
    deals = []
    for name in NAMES:
        slug = name.lower().replace(" ", "-")
        text = (HERE / "agreements" / f"{slug}.txt").read_text()
        answers = {u: {k: a[k] for k in ("status", "clause", "weeks")} for u, a in read_by_rules(text).items()}
        unread = name == "Medical records"
        deals.append(Agreement(id=slug, name=name, text=text, unread=unread, answers=OLD_RECORDS if unread else answers))
    tables = [(HERE / f"{t}.csv").read_text() for t in ("team", "groundwork", "requests")]
    wb, errors, _ = from_sheets(*tables, deals, {})
    if wb is None:
        raise ValueError(errors)
    return wb


def sample() -> Workbook:
    return _build().model_copy(deep=True)
