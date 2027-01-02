"""The reading step: values with the words they stand on. It decides nothing.

Any class with `read(folder) -> list[Reading]` can take this place.
"""

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from .values import DATE, PARSERS

RECORDED = Path(__file__).parent / "data" / "readings.json"


@dataclass(frozen=True)
class Reading:
    doc: str
    page: int
    field: str
    value: object
    quote: str


class Reader(Protocol):
    def read(self, folder) -> list[Reading]: ...


class RecordedReader:
    """Answers written beforehand for the shown folder, three of them wrong on purpose."""

    def __init__(self, path=RECORDED):
        self.rows = json.loads(Path(path).read_text(encoding="utf-8"))

    def read(self, folder):
        return [Reading(*row) for row in self.rows if row[0] in folder.papers]


_DAY = rf"(?:{DATE.pattern})"
_SIGNED = r"(?m)^[A-Z][^\n:]*: By: [^\n]+$"
_DATED = rf"(?m)^(?:Dated(?: and signed)?|Issued|Version \d+,|Commitment Date:|Report date:) ?{_DAY}"
_NAME = r"[^\n]*?(?:LLC|L\.L\.C\.)"

PATTERNS = {
    "term-sheet": [
        ("borrower", rf"Borrower: {_NAME}"),
        ("lender", r"Lender: [^\n]*?LP"),
        ("loan", r"loan of up to \$[\d,]+(?: million| MM)?"),
        ("mw", r"system of [\d,]+ (?:MW|kW)"),
        ("mwh", r"and [\d,]+ MWh"),
        ("acres", r"approximately [\d.,]+ acres"),
        ("planned_closing", rf"Planned Closing Date: {_DAY}"),
        ("signed_on", rf"Dated and signed {_DAY}"),
        ("min_lease_years", r"at least \d+ years"),
        ("max_age_days", r"not more than \d+ days"),
    ],
    "site-lease": [
        ("borrower_name", rf"Tenant: {_NAME}"),
        ("acres", r"approximately [\d.,]+ acres"),
        ("lease_years", r"term of this Lease is [^\n]*?\(\d+\) years"),
        ("lease_start", rf"years from {_DAY}"),
    ],
    "lease-amendment-1": [],
    "lease-amendment-2": [
        ("lease_years", r"term of this Lease is [^\n]*?\(\d+\) years"),
        ("lease_start", rf"years from {_DAY}"),
    ],
    "landlord-certificate": [],
    "grid-agreement": [
        ("borrower_name", r"and [^\n]*?LLC \(Interconnection Customer\)"),
        ("mw", r"Interconnection Service of [\d,]+ (?:MW|kW)"),
    ],
    "grid-amendment": [("mw", r"Interconnection Service is limited to [\d,]+ (?:MW|kW)")],
    "capacity-contract": [
        ("borrower_name", rf"Seller: {_NAME}"),
        ("delivery_start", rf"Guaranteed Commercial Operation Date is {_DAY}"),
    ],
    "construction-contract": [
        ("borrower_name", rf"Owner: {_NAME}"),
        ("completion", rf"Guaranteed Substantial Completion Date is {_DAY}"),
    ],
    "battery-supply": [
        ("borrower_name", rf"Buyer: {_NAME}"),
        ("mwh", r"measured at the battery terminals: [\d,]+ MWh"),
    ],
    "county-permit": [("borrower_name", rf"Permit holder: {_NAME}")],
    "environmental-report": [
        ("borrower_name", rf"Prepared for {_NAME}"),
        ("report_date", rf"(?:Report date|Transmittal date): {_DAY}"),
    ],
    "engineer-report": [("spare_explained", r"is spare capacity for [^.\n]*")],
    "title-commitment": [
        ("borrower_name", rf"leasehold of {_NAME}"),
        ("acres", r"containing [\d.,]+ acres"),
        ("lapses", rf"terminates if the policy is not issued by {_DAY}"),
    ],
    "insurance-certificate": [
        ("borrower_name", rf"Named insured: {_NAME}"),
        ("additional_insured", r"Additional insured: [^\n]+"),
        ("loss_payee", r"Loss payee: [^\n]+"),
    ],
    "equity-letter": [
        ("borrower_name", r"equity of [^\n]*? to [^\n]*?LLC(?= alongside)"),
        ("loan", r"construction loan of (?:USD |\$)[\d.,]+(?: million| MM)?"),
        ("lapses", rf"commitment expires on {_DAY}"),
    ],
    "financial-model": [("loan", r"Construction loan: (?:USD |\$)[\d.,]+(?: million| MM)?")],
}


class PatternReader:
    """Fixed text patterns, used for any folder that has no recorded answers."""

    def read(self, folder):
        found = []
        for kind, paper in folder.papers.items():
            if paper.draft or kind not in PATTERNS:
                continue
            patterns = [*PATTERNS[kind], ("signature", _SIGNED)]
            if kind != "term-sheet":
                patterns.append(("dated", _DATED))
            for number, page in enumerate(paper.pages, 1):
                for field, pattern in patterns:
                    for match in re.finditer(pattern, page):
                        quote = match.group(0)
                        # The equity letter names the sponsor first; the borrower follows "to".
                        words = quote.rsplit(" to ", 1)[-1] if (kind, field) == ("equity-letter", "borrower_name") \
                            else quote
                        value = PARSERS[field](words)
                        if value is not None:
                            found.append(Reading(kind, number, field, value, quote))
        return found
