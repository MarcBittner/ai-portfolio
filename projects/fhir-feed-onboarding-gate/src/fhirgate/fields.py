"""Target fields: a small FHIR R4 subset (Patient, ExplanationOfBenefit) and the checks a column must pass."""

from __future__ import annotations

import re
from datetime import date

ICD10 = re.compile(r"^[A-TV-Z]\d[0-9A-Z](\.[0-9A-Z]{1,4})?$")
CPT = re.compile(r"^(\d{5}|[A-V]\d{4})$")


def iso_date(v: str) -> str | None:
    m = re.fullmatch(r"(\d{4})-?(\d{2})-?(\d{2})", v) or None
    if m:
        y, mo, d = m.groups()
    elif m := re.fullmatch(r"(\d{2})/(\d{2})/(\d{4})", v):
        mo, d, y = m.groups()
    else:
        return None
    try:
        return date(int(y), int(mo), int(d)).isoformat()
    except ValueError:
        return None


def npi_ok(v: str) -> bool:
    """Luhn check digit over the NPI with the 80840 card-issuer prefix (CMS NPI standard)."""
    if not re.fullmatch(r"\d{10}", v):
        return False
    total = 24
    for i, ch in enumerate(reversed(v[:9])):
        n = int(ch) * (2 if i % 2 == 0 else 1)
        total += n // 10 + n % 10
    return (10 - total % 10) % 10 == int(v[9])


def money(v: str) -> float | None:
    try:
        n = float(v.replace("$", "").replace(",", ""))
    except ValueError:
        return None
    return n if 0 <= n < 10_000_000 else None


def gender(v: str) -> str | None:
    return {"m": "male", "f": "female", "male": "male", "female": "female", "u": "unknown"}.get(v.lower())


FIELDS: dict[str, tuple[str, object]] = {
    "Patient.identifier": ("member id", lambda v: bool(re.fullmatch(r"[A-Z]{1,3}-?\d{4,10}", v))),
    "Patient.name.family": ("last name", lambda v: bool(re.fullmatch(r"[A-Za-z][A-Za-z' -]+", v))),
    "Patient.name.given": ("first name", lambda v: bool(re.fullmatch(r"[A-Za-z][A-Za-z' -]+", v))),
    "Patient.birthDate": ("date of birth", lambda v: (iso_date(v) or "9999") < "2027"),
    "Patient.gender": ("sex", lambda v: gender(v) is not None),
    "Claim.identifier": ("claim number", lambda v: bool(re.fullmatch(r"[A-Z0-9-]{6,20}", v))),
    "Claim.billablePeriod.start": ("date of service", lambda v: (iso_date(v) or "") >= "2020"),
    "Claim.provider.npi": ("billing provider NPI", lambda v: bool(re.fullmatch(r"\d{10}", v))),
    "Claim.diagnosis.code": ("ICD-10 diagnosis code", lambda v: bool(ICD10.match(v))),
    "Claim.item.productOrService": ("CPT/HCPCS procedure code", lambda v: bool(CPT.match(v))),
    "Claim.total": ("billed amount", lambda v: money(v) is not None),
    "Claim.payment.amount": ("paid amount", lambda v: money(v) is not None),
}


def fits(field: str, values: list[str]) -> float:
    """Share of non-empty sample values that pass the field's check."""
    vals = [v for v in values if v]
    check = FIELDS[field][1]
    return sum(1 for v in vals if check(v)) / len(vals) if vals else 0.0
