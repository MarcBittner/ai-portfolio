"""An invented company. The limits are sample values a company might have agreed, not the text of the standards."""
from datetime import date

from .model import Book, Evidence

AS_OF, FRIDAY_AS_OF = date(2027, 1, 4), date(2027, 1, 11)

REGIMES = [
    {"id": "soc2", "name": "SOC 2 Type 2", "start": "2026-07-01", "date": "2027-06-30"},
    {"id": "iso", "name": "ISO 27001", "date": "2027-04-12"},
    {"id": "fedramp", "name": "FedRAMP Moderate", "date": "2027-03-15"},
    {"id": "cmmc", "name": "CMMC Level 2", "date": "2027-02-22"},
]
SYSTEMS = [
    {"id": "corp", "name": "Identity and laptops", "owner": "Corporate IT", "scope": ["soc2", "iso", "fedramp", "cmmc"]},
    {"id": "commercial", "name": "Commercial platform", "owner": "Cloud Operations", "scope": ["soc2", "iso"], "core": ["soc2", "iso"]},
    {"id": "gov", "name": "Government platform", "owner": "Cloud Operations", "scope": ["soc2", "iso", "fedramp", "cmmc"], "core": ["fedramp", "cmmc"]},
    {"id": "build", "name": "Build and image farm", "owner": "Infrastructure Engineering", "scope": ["soc2", "iso", "fedramp", "cmmc"]},
]


def _control(id_, name, measure, unit, better, systems, tests, fix_days, hours, risk, points, **more):
    names = ("soc2", "iso", "fedramp", "cmmc")
    return {"id": id_, "name": name, "measure": measure, "unit": unit, "more_is_better": better == "more", "systems": systems.split(),
            "tests": {r: dict(zip(("ref", "limit", "window"), t, strict=True)) for r, t in zip(names, tests, strict=True) if t},
            "fix_days": fix_days, "hours": hours, "risk": risk, "points": points} | more


CONTROLS = [
    _control("mfa", "Multifactor sign-in", "Accounts that must use it", "%", "more", "corp commercial gov build",
             [("CC6.1", 95, 3), ("A.8.5", 95, 180), ("IA-2(1)", 100, 90), ("3.5.3", 100, 90)], 60, 2, "high", 5),
    _control("review", "Access review", "Accounts reviewed", "%", "more", "corp commercial gov build",
             [("CC6.2", 100, 3), ("A.5.18", 100, 180), ("AC-2", 100, 90), ("3.1.1", 100, 90)], 14, 6, "moderate", 5),
    _control("leavers", "Leavers shut out", "Slowest account closed after leaving", "h", "less", "corp",
             [("CC6.3", 72, 3), ("A.5.11", 72, 180), ("PS-4", 24, 90), ("3.9.2", 24, 90)], 21, 2, "moderate", 5),
    _control("logs", "Logs kept", "Days of logs that can be searched", "days", "more", "commercial gov build",
             [("CC7.2", 90, 6), ("A.8.15", 90, 180), ("AU-11", 365, 90), ("3.3.1", 90, 90)], 0, 1, "moderate", 5, grows_daily=True),
    _control("flaws", "Flaws fixed", "Oldest open high finding", "days", "less", "commercial gov build",
             [("CC7.1", 45, 3), ("A.8.8", 45, 90), ("SI-2", 30, 30), ("3.11.3", 30, 30)], 20, 3, "high", 1),
    _control("scans", "Scans with a login", "Machines and images scanned", "%", "more", "corp commercial gov build",
             [("CC7.1", 90, 3), ("A.8.8", 90, 90), ("RA-5", 100, 30), ("3.11.2", 95, 30)], 10, 2, "high", 5),
    _control("crypto", "FIPS-validated encryption", "Connections that use it", "%", "more", "gov build",
             [None, None, ("SC-13", 100, 90), ("3.13.11", 100, 90)], 70, 4, "high", 3, plan_exempt=True),
    _control("baseline", "Hardened baseline", "Machines and images that match", "%", "more", "corp commercial gov build",
             [("CC8.1", 90, 3), ("A.8.9", 90, 180), ("CM-6", 95, 60), ("3.4.2", 95, 60)], 28, 3, "moderate", 5),
    _control("training", "Security training", "Staff who finished it", "%", "more", "corp",
             [("CC1.4", 95, 12), ("A.6.3", 95, 365), ("AT-2", 100, 180), ("3.2.1", 100, 180)], 21, 1, "low", 5),
    _control("exercise", "Incident exercise", "Exercises held with a report", "", "more", "gov commercial",
             [("CC7.4", 1, 12), ("A.5.24", 1, 365), ("IR-3", 1, 365), ("3.6.3", 1, 365)], 30, 8, "moderate", 1),
    _control("restore", "Restore test", "Slowest restore", "h", "less", "commercial gov",
             [("A1.3", 24, 6), ("A.8.13", 24, 365), ("CP-9", 12, 180), None], 45, 5, "moderate", 0),
    _control("lock", "Screen lock", "Longest idle time before lock", "min", "less", "corp",
             [("CC6.1", 30, 6), ("A.8.1", 30, 365), ("AC-11", 15, 90), ("3.1.10", 15, 90)], 7, 1, "low", 1),
]

READINGS = """
mfa corp 2026-08-12 100, 2026-11-18 100
mfa commercial 2026-08-12 98, 2026-11-18 99
mfa gov 2026-08-13 100, 2026-12-08 100
mfa build 2026-08-13 96, 2026-12-21 96
review corp 2026-09-08 100, 2026-12-10 100
review commercial 2026-09-08 100
review gov 2026-09-09 100, 2026-12-09 100
review build 2026-09-10 100, 2026-12-10 100
leavers corp 2026-09-15 20, 2026-12-15 41
logs commercial 2026-09-01 180, 2026-12-18 180
logs gov 2026-09-01 163, 2026-12-18 271
logs build 2026-09-01 292, 2026-12-18 400
flaws commercial 2026-09-21 38, 2026-12-21 33
flaws gov 2026-09-21 24, 2026-12-21 26
flaws build 2026-09-21 29, 2026-12-21 36
scans corp 2026-09-21 97, 2026-12-21 96
scans commercial 2026-09-21 94, 2026-12-21 95
scans gov 2026-09-21 100, 2026-12-21 100
scans build 2026-09-21 100, 2026-12-21 100
crypto gov 2026-12-08 100
crypto build 2026-12-08 100
baseline corp 2026-09-22 96, 2026-12-14 97
baseline commercial 2026-09-22 93, 2026-12-14 92
baseline gov 2026-09-22 98, 2026-12-14 99
baseline build 2026-09-22 97, 2026-12-14 96
training corp 2026-11-30 97
exercise gov 2026-10-20 1
exercise commercial 2026-10-20 1
restore commercial 2026-10-06 19
restore gov 2026-10-07 15
lock corp 2026-10-12 15
"""
FRIDAY = """
mfa build 2027-01-08 98
training corp 2027-01-08 100
leavers corp 2027-01-07 19
flaws build 2027-01-08 21
crypto gov 2027-01-08 82
"""


def readings(text: str) -> list[Evidence]:
    out = []
    for line in text.strip().splitlines():
        control, system, rest = line.split(" ", 2)
        for one in rest.split(", "):
            day, value = one.split()
            out.append(Evidence(control=control, system=system, date=day, value=value))
    return out


def sample() -> Book:
    return Book(as_of=AS_OF, regimes=REGIMES, systems=SYSTEMS, controls=CONTROLS, evidence=readings(READINGS), points_lost_elsewhere=6)


def with_evidence(book: Book, text: str, as_of: date) -> Book:
    return Book.model_validate(book.model_dump() | {"as_of": as_of, "evidence": [e.model_dump() for e in [*book.evidence, *readings(text)]]})
