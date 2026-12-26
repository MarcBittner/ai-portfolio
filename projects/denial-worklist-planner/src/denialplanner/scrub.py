"""Claim edits. Every edit reads the claim as submitted and names the field that is wrong.

An edit of severity "error" blocks resubmission. The coverage identity edit also blocks bulk work,
because only a person may decide whose coverage a claim belongs to.
"""
from datetime import date

NPI_PREFIX = "80840"


def npi_check_digit(first_nine: str) -> int:
    """The tenth digit of an NPI: Luhn over 80840 and the first nine digits."""
    digits = [int(c) for c in NPI_PREFIX + first_nine]
    total = 0
    for position, digit in enumerate(reversed(digits), start=1):
        if position % 2 == 1:
            digit *= 2
            if digit > 9:
                digit -= 9
        total += digit
    return (10 - total % 10) % 10


def npi_valid(npi: str | None) -> bool:
    npi = (npi or "").strip()
    if len(npi) != 10 or not npi.isdigit() or npi[0] not in "12":
        return False
    return npi_check_digit(npi[:9]) == int(npi[9])


def finding(code: str, severity: str, field: str, message: str, fix_class: str) -> dict:
    return {"code": code, "severity": severity, "field": field, "message": message, "fix_class": fix_class}


def _coverage_edits(claim: dict, today: date) -> list[dict]:
    out = []
    coverage, patient = claim.get("coverage"), claim["patient"]
    if not coverage:
        out.append(finding("COVERAGE_MISSING", "error", "coverage_id",
                           "The claim carries no coverage.", "coverage"))
        return out
    same_person = (coverage["subscriber_name"] == patient["name"]
                   and coverage["subscriber_dob"] == patient["dob"])
    if coverage["relationship"] == "self" and not same_person:
        out.append(finding(
            "COVERAGE_IDENTITY", "error", "coverage_id",
            f"Coverage {coverage['member_id']} is held by {coverage['subscriber_name']}"
            f" born {coverage['subscriber_dob']}, filed as the patient. The patient is"
            f" {patient['name']} born {patient['dob']}.", "coverage"))
    if coverage["relationship"] != "self" and same_person:
        out.append(finding("COVERAGE_RELATIONSHIP", "error", "coverage_id",
                           f"The subscriber is the patient but the claim files the relationship as"
                           f" {coverage['relationship']}.", "coverage"))
    if coverage["payer_id"] != claim["payer_id"]:
        out.append(finding("COVERAGE_PAYER", "error", "coverage_id",
                           "The coverage belongs to another payer than the one billed.", "coverage"))
    dos = claim["dos"]
    if dos < coverage["active_from"] or (coverage["active_to"] and dos > coverage["active_to"]):
        out.append(finding("COVERAGE_TERMINATED", "error", "coverage_id",
                           f"Coverage ran {coverage['active_from']} to {coverage['active_to'] or 'open'}"
                           f" and the date of service is {dos}.", "coverage"))
    if not coverage["verified_on"]:
        out.append(finding("COVERAGE_UNVERIFIED", "warning", "coverage_id",
                           "This coverage has never been checked with the payer.", "coverage"))
    elif (today - coverage["verified_on"]).days > 180:
        out.append(finding("COVERAGE_STALE", "warning", "coverage_id",
                           f"Coverage last checked {coverage['verified_on']}, over 180 days ago.", "coverage"))
    return out


def _line_edits(claim: dict) -> list[dict]:
    out = []
    rules, lines = claim["cpt_rules"], claim["lines"]
    dx_count = len(claim["diagnoses"])
    for line in lines:
        rule = rules.get(line["cpt"])
        where = f"line {line['position']} ({line['cpt']})"
        if rule is None:
            out.append(finding("CPT_UNKNOWN", "error", f"lines[{line['position']}].cpt",
                               f"{where} is not in the fee schedule.", "appeal"))
            continue
        for modifier in [m for m in line["modifiers"] if m]:
            if modifier not in rule["allowed_modifiers"]:
                out.append(finding("MODIFIER_INVALID", "error", f"lines[{line['position']}].modifiers",
                                   f"{where} carries modifier {modifier}. This code takes"
                                   f" {', '.join(rule['allowed_modifiers']) or 'no modifier'}.", "modifier"))
        if line["pos"] not in rule["allowed_pos"]:
            out.append(finding("POS_INVALID", "error", f"lines[{line['position']}].pos",
                               f"{where} was billed at place of service {line['pos']}. This code is paid at"
                               f" {', '.join(rule['allowed_pos'])}.", "modifier"))
        if line["units"] > rule["mue_limit"]:
            out.append(finding("UNITS_EXCEED", "error", f"lines[{line['position']}].units",
                               f"{where} bills {line['units']} units against a limit of"
                               f" {rule['mue_limit']}.", "units"))
        bad_pointers = [p for p in line["dx_pointers"] if p < 1 or p > dx_count]
        if bad_pointers:
            out.append(finding("DX_POINTER_INVALID", "error", f"lines[{line['position']}].dx_pointers",
                               f"{where} points at diagnosis {bad_pointers[0]} and the claim carries"
                               f" {dx_count}.", "diagnosis"))
        if rule["auth_required"] and not (claim.get("prior_auth") or "").strip():
            out.append(finding("AUTH_MISSING", "error", "prior_auth",
                               f"{where} needs prior authorisation and the claim carries none.", "auth"))
    return out


def scrub(claim: dict, today: date) -> list[dict]:
    """Every edit on one claim, errors first."""
    out: list[dict] = []
    if not npi_valid(claim.get("rendering_npi")):
        given = (claim.get("rendering_npi") or "").strip()
        out.append(finding("NPI_INVALID", "error", "rendering_npi",
                           f"Rendering provider NPI {given or '(empty)'} fails the check digit." if given
                           else "The claim carries no rendering provider NPI.", "npi"))
    out += _coverage_edits(claim, today)
    out += _line_edits(claim)
    if not claim["lines"]:
        out.append(finding("NO_LINES", "error", "lines", "The claim has no service line.", "appeal"))
    if not claim["diagnoses"]:
        out.append(finding("NO_DIAGNOSIS", "error", "diagnoses", "The claim has no diagnosis.", "diagnosis"))
    order = {"error": 0, "warning": 1}
    return sorted(out, key=lambda f: order[f["severity"]])


def blocking(findings: list[dict]) -> list[dict]:
    return [f for f in findings if f["severity"] == "error"]
