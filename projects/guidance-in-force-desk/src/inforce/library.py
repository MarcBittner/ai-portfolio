"""An invented agency's handbook and notices. No text here is a real housing rule."""
import re
from dataclasses import dataclass

from .versions import NoticeError, Version, parse_notice

HANDBOOK = "Handbook R-100"
SECTIONS = [
    ("2.1", "Waiting list order", "The agency selects families from the waiting list by preference and then by the date and "
     "time of application. A family that declines two offers without good cause moves to the end of the waiting list."),
    ("2.3", "Students", "A full-time student under age 24 who lives apart from the parents is eligible only when the "
     "student's own income and the parents' income both qualify. A student who is a veteran or a parent is exempt from "
     "this test."),
    ("3.1", "Reporting a change in income", "A family must report an increase in income within 30 days. The agency "
     "processes an interim review when adjusted income changes by 10 percent or more."),
    ("3.2", "Documents that verify income", "Income documents such as pay stubs must be dated within 60 days before the "
     "agency receives them. The agency needs two consecutive pay stubs for each job."),
    ("3.4", "Certifying assets", "The agency may accept a signed statement from the family when net family assets are "
     "$5,000 or less. Above that amount the agency verifies every asset with documents."),
    ("3.5", "Minimum rent", "The minimum rent is $50 a month. A family that lost its income may request a hardship "
     "exemption, and the agency suspends the minimum rent from the month after the request."),
    ("3.6", "Medical expense deduction", "The agency deducts unreimbursed medical expenses that exceed 3 percent of annual "
     "income for an elderly or disabled family."),
    ("4.1", "Voucher term", "A voucher is valid for 60 days from the day it is issued. The agency may extend the housing "
     "search once by 30 days when the family asks in writing before the voucher ends."),
    ("4.2", "Payment standard", "The agency sets its payment standard between 90 and 110 percent of the published fair "
     "market rent for the unit size."),
    ("4.4", "Moving to another area", "A family may move its voucher to another agency's area after living 12 months in "
     "the first area. The first agency sends the file to the receiving agency within 10 business days."),
    ("5.1", "First inspection", "The agency inspects the unit within 15 days after the owner asks for approval of the "
     "tenancy. No payment starts before the unit passes inspection."),
    ("5.2", "Repair deadlines", "The owner repairs a life-threatening defect within 24 hours. Every other defect is "
     "repaired within 30 days after the inspection."),
    ("6.1", "Eviction notice for unpaid rent", "The landlord gives the tenant written notice at least 14 days before "
     "filing an eviction for unpaid rent. The notice states the amount owed."),
    ("6.2", "Asking for a hearing", "A family may ask for an informal hearing within 10 business days after the date of "
     "the decision letter. Assistance continues until the hearing decision."),
    ("7.1", "Keeping records", "The agency keeps the tenant file and its records for 3 years after assistance ends."),
]

NOTICES = [
    """NOTICE 2026-02
Issued: 2026-02-10

Amends section 4.1
Programs: Vouchers
Applies to: actions effective on or after 2026-03-01
Until: 2026-12-31
Text: A voucher is valid for 120 days from the day it is issued. The agency may extend the housing search by 60 days when the family asks in writing before the voucher ends.
""",
    """NOTICE 2026-04
Issued: 2026-05-05

Amends section 3.4
Programs: all
Applies to: actions effective on or after 2026-07-01
Text: The agency may accept a signed statement from the family when net family assets are $50,000 or less. Above that amount the agency verifies every asset with documents.

Amends section 3.6
Programs: all
Applies to: applications received on or after 2026-07-01
Text: The agency deducts unreimbursed medical expenses that exceed 10 percent of annual income for an elderly or disabled family.
""",
    """NOTICE 2026-06
Issued: 2026-06-20

Amends section 6.1
Programs: Public housing, Project-based
Applies to: actions effective on or after 2026-08-01
Text: The landlord gives the tenant written notice at least 30 days before filing an eviction for unpaid rent. The notice states the amount owed and how to ask for a hardship exemption.
""",
]

NEXT_NOTICE = """NOTICE 2027-01
Issued: 2026-12-15

Amends section 3.4
Programs: all
Applies to: actions effective on or after 2027-01-01
Text: The agency may accept a signed statement from the family when net family assets are $55,000 or less. Above that amount the agency verifies every asset with documents.

Amends section 4.1
Programs: Vouchers
Applies to: actions effective on or after 2027-01-01
Until: 2027-06-30
Text: A voucher is valid for 120 days from the day it is issued. The agency may extend the housing search once by 30 days when the family asks in writing before the voucher ends.

Adds section 5.3 Video inspections
Programs: Vouchers, Project-based
Applies to: actions effective on or after 2027-01-01
Text: The agency may inspect a unit by live video when the owner has passed the last two inspections. A video inspection does not replace the first inspection.
"""

CASES = [
    {"label": "Signed statement for savings", "question": "Tenant Rosa Alvarez (SSN 123-45-6789) has $48,000 in savings. "
     "Can the agency accept a signed statement for her assets, or do we need documents?",
     "program": "Public housing", "action_date": "2026-09-01", "application_date": None},
    {"label": "Voucher issued in January", "question": "How many days does the family have before the voucher ends?",
     "program": "Vouchers", "action_date": "2027-01-12", "application_date": None},
    {"label": "Medical costs", "question": "What share of income do medical expenses have to exceed before we deduct them?",
     "program": "Public housing", "action_date": "2026-10-01", "application_date": None},
    {"label": "Not in the handbook", "question": "Can the agency buy new laptops for its call center?",
     "program": "Vouchers", "action_date": "2026-11-02", "application_date": None},
]

GIVEN = [
    ("Up to what amount of net assets is a signed statement enough?",
     "Vouchers", "2026-11-02", None),
    ("Up to what amount of net assets is a signed statement enough?",
     "Public housing", "2027-01-20", None),
    ("How long is the voucher valid?", "Vouchers", "2026-12-28", None),
    ("How long is the voucher valid?", "Vouchers", "2027-01-12", None),
    ("How many days notice before filing an eviction for unpaid rent?",
     "Public housing", "2026-12-10", None),
]

# question, program, action date, application date, expected section and source (None: must not answer).
# The expected column was filled in by reading the handbook and notices, before any search was run.
RELEASE = [
    ("Can a family with $20,000 in the bank just sign a statement about its assets?",
     "Vouchers", "2026-06-30", None, "3.4", HANDBOOK),
    ("Can a family with $20,000 in the bank just sign a statement about its assets?",
     "Vouchers", "2026-07-01", None, "3.4", "Notice 2026-04"),
    ("How long is a new voucher valid?", "Vouchers", "2026-02-28", None, "4.1", HANDBOOK),
    ("How long is a new voucher valid?", "Vouchers", "2026-12-31", None, "4.1", "Notice 2026-02"),
    ("How long is a new voucher valid?", "Vouchers", "2027-01-04", None, "4.1", HANDBOOK),
    ("How much notice does a tenant get before an eviction for unpaid rent is filed?",
     "Public housing", "2026-08-01", None, "6.1", "Notice 2026-06"),
    ("How much notice does a tenant get before an eviction for unpaid rent is filed?",
     "Vouchers", "2026-08-01", None, "6.1", HANDBOOK),
    ("When do medical expenses count as a deduction?", "Project-based", "2026-09-01", "2026-06-30", "3.6", HANDBOOK),
    ("When do medical expenses count as a deduction?", "Project-based", "2026-09-01", "2026-07-01", "3.6", "Notice 2026-04"),
    ("How fast must the owner repair a life-threatening defect?", "Vouchers", "2026-09-01", None, "5.2", HANDBOOK),
    ("How old may a pay stub be?", "Public housing", "2026-09-01", None, "3.2", HANDBOOK),
    ("How long does a family have to ask for a hearing?", "Vouchers", "2026-09-01", None, "6.2", HANDBOOK),
    ("For how many years do we keep the file?", "Vouchers", "2026-09-01", None, "7.1", HANDBOOK),
    ("Which color should the lobby be painted?", "Public housing", "2026-09-01", None, None, None),
    ("May staff work from home on Fridays?", "Vouchers", "2026-09-01", None, None, None),
]


@dataclass
class Library:
    versions: list[Version]
    documents: list[dict]

    def sections(self) -> dict[str, list[Version]]:
        out: dict[str, list[Version]] = {}
        for v in self.versions:
            out.setdefault(v.section, []).append(v)
        return out


def build(extra: list[str]) -> Library:
    """The sample library plus the notices this visitor published, in order."""
    versions = [Version.of(s, title, HANDBOOK, "2023-11-15", "2024-01-01", text) for s, title, text in SECTIONS]
    documents = [{"source": HANDBOOK, "issued": "2023-11-15", "sections": [s for s, _, _ in SECTIONS],
                  "text": "\n\n".join(f"Section {s} {title}\n{text}" for s, title, text in SECTIONS)}]
    for text in [*NOTICES, *extra]:
        number = re.match(r"\s*NOTICE (\d{4}-\d{2,3})\s*$", text, re.IGNORECASE | re.MULTILINE)
        if number and any(d["source"] == f"Notice {number[1]}" for d in documents):
            raise NoticeError(f"Notice {number[1]} is already published. A correction needs its own number.")
        items = parse_notice(text, {v.section: v.title for v in versions})
        versions += items
        documents.append({"source": items[0].source, "issued": items[0].issued.isoformat(),
                          "sections": [v.section for v in items], "text": text})
    return Library(versions, documents)
