"""Reads the facts a notarized statement has to carry, and remembers the line each one came from."""

import re
from datetime import date, datetime

DATE = r"([A-Z][a-z]+ \d{1,2}, \d{4}|\d{4}-\d{2}-\d{2}|\d{1,2}/\d{1,2}/\d{4})"
NAME = r"([A-Z][\w.'’-]*(?: [A-Z][\w.'’-]*){1,4})"

PATTERNS = {
    "signer": rf"\bI, {NAME}, am\b",
    "title": r"\bam (?:the |an? )?([A-Z][\w ]{2,40}?) of\b",
    "entity": r"\bof (?:the )?([A-Z0-9][^\n]{2,118}?)\.?\s*$",
    "tax_number": r"[Tt]ax number(?: on file)?:?\s*(\d{2}-?\d{7})\b",
    "signature": rf"^\s*Signed(?: by)?:\s*{NAME}\s*$",
    "signed_on": rf"^\s*Date signed:\s*{DATE}",
    "sworn_on": rf"\bsworn (?:to )?before me on {DATE}",
    "commission_expires": rf"\bcommission expires:?\s*{DATE}",
}
LABELS = {
    "signer": "Person making the statement",
    "title": "Their title",
    "entity": "Applicant",
    "tax_number": "Tax number",
    "signature": "Signature",
    "signed_on": "Date signed",
    "sworn_on": "Date sworn before the notary",
    "commission_expires": "Notary commission expires",
}


def parse_date(text: str) -> date | None:
    for form in ("%B %d, %Y", "%b %d, %Y", "%Y-%m-%d", "%m/%d/%Y"):
        try:
            return datetime.strptime(text, form).date()
        except ValueError:
            continue
    return None


def read(text: str) -> dict[str, dict]:
    """One entry for each fact. A fact stated twice with different values has a problem, not a value."""
    lines = text.splitlines()
    out = {}
    for name, pattern in PATTERNS.items():
        found = []
        for number, line in enumerate(lines, 1):
            # Only the sentence "I, ..., am ... of ..." names the title and the applicant.
            if name in ("title", "entity") and not re.search(PATTERNS["signer"], line):
                continue
            match = re.search(pattern, line, re.I if name in ("sworn_on", "commission_expires") else 0)
            if match:
                found.append({"value": match[1].strip(), "line": number, "quote": line.strip()[:200]})
        out[name] = _settle(name, found)
    return out


def _settle(name: str, found: list[dict]) -> dict:
    blank = {"value": None, "line": None, "quote": None}
    if not found:
        return {**blank, "problem": "not found in the document"}
    if name.endswith("_on") or name.endswith("expires"):
        for item in found:
            day = parse_date(item["value"])
            if day is None:
                return {**item, "value": None, "problem": f"{item['value']} is not a real date"}
            item["value"] = day.isoformat()
    if name == "tax_number":
        for item in found:
            digits = item["value"].replace("-", "")
            item["value"] = f"{digits[:2]}-{digits[2:]}"
    if len({item["value"] for item in found}) > 1:
        places = " and ".join(f"{i['value']} on line {i['line']}" for i in found[:3])
        return {**blank, "problem": f"stated twice: {places}"}
    return {**found[0], "problem": None}
