"""Read the files a health plan sends. Every refusal names the file and the line."""
import csv
import io
import re
import sqlite3
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

SQL = (Path(__file__).parent / "claims.sql").read_text()
MEASURES = {"statin": "Cholesterol (statins)", "ras": "Blood pressure (RAS drugs)", "diabetes": "Diabetes (not insulin)"}
DRUGS = {
    "statin": ["atorvastatin", "rosuvastatin", "simvastatin", "pravastatin", "lovastatin"],
    "ras": ["lisinopril", "losartan", "valsartan", "ramipril", "benazepril", "olmesartan"],
    "diabetes": ["metformin", "glipizide", "glimepiride", "sitagliptin", "pioglitazone", "empagliflozin"],
}
# One fill of these takes the member out of that measure.
EXCLUDES = {"insulin glargine": "diabetes", "insulin lispro": "diabetes", "sacubitril-valsartan": "ras"}
MAX_MEMBERS = 1500
MAX_ROWS = 40_000


class InputError(ValueError):
    pass


@dataclass(frozen=True)
class Fill:
    rx: str
    drug: str
    day: date
    supply: int
    reversed: bool


@dataclass
class Course:
    """One member's fills for one measure."""
    member: str
    measure: str
    fills: list[Fill]
    end: date
    stays: list[tuple[date, date]] = field(default_factory=list)
    excluded: str | None = None


def rows(text: str, name: str, need: list[str]) -> list[tuple[int, dict]]:
    body = text.lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n")
    above = len(body) - len(body.lstrip("\n"))  # blank lines before the header still count as lines
    reader = csv.DictReader(io.StringIO(body[above:]))
    try:
        have = [(f or "").strip().lower() for f in reader.fieldnames or []]
    except csv.Error as e:
        raise InputError(f"{name}: not a readable CSV file ({e}).") from None
    missing = [c for c in need if c not in have]
    if text.strip() and missing:
        raise InputError(f"{name}: the first line needs the columns {', '.join(need)}. Missing: {', '.join(missing)}.")
    out = []
    try:
        for r in reader:
            row = {(k or "").strip().lower(): v.strip() if isinstance(v, str) else "" for k, v in r.items()}
            if any(row.values()):
                out.append((above + reader.line_num, row))
            if len(out) > MAX_ROWS:
                raise InputError(f"{name}: more than {MAX_ROWS} lines. Split the file.")
    except csv.Error as e:
        raise InputError(f"{name}: not a readable CSV file ({e}).") from None
    return out


def day(text: str, name: str, line: int) -> date:
    try:
        return date.fromisoformat(text)
    except ValueError:
        raise InputError(f"{name}, line {line}: '{text[:30]}' is not a date like 2026-10-12.") from None


def load(claims: str, members: str, stays: str, year: int, today: date | None = None) -> tuple[list[Course], list[str]]:
    notes = []
    enrolled: dict[str, date] = {}
    for n, r in rows(members, "Members", ["member_id", "enrolled_to"]):
        enrolled[r["member_id"]] = day(r["enrolled_to"], "Members", n) if r["enrolled_to"] else date(year, 12, 31)
    if len(enrolled) > MAX_MEMBERS:
        raise InputError(f"Members: at most {MAX_MEMBERS} members at a time.")

    tx, unknown, strangers, other_year = [], set(), set(), 0
    later = 0
    known = {d for ds in DRUGS.values() for d in ds}
    paid_other: dict[tuple, str] = {}  # member, measure, prescription, date -> a drug that excludes
    for n, r in rows(claims, "Pharmacy claims", ["member_id", "rx_number", "fill_date", "drug", "days_supply", "type"]):
        drug, kind = r["drug"].lower(), r["type"].upper()
        when = day(r["fill_date"], "Pharmacy claims", n)
        if kind not in ("B1", "B2"):
            raise InputError(f"Pharmacy claims, line {n}: type must be B1 (billed) or B2 (reversed), not '{r['type'][:20]}'.")
        if when.year != year:
            other_year += 1
            continue
        if today and when > today:
            later += 1
            continue
        if drug in EXCLUDES:
            claim = r["member_id"], EXCLUDES[drug], r["rx_number"], when
            if kind == "B1":
                paid_other[claim] = drug
            else:
                paid_other.pop(claim, None)
            continue
        if drug not in known:
            unknown.add(drug[:30])
            continue
        if r["member_id"] not in enrolled:
            strangers.add(r["member_id"])
            continue
        if not re.fullmatch("[0-9]{1,3}", r["days_supply"]) or not 1 <= int(r["days_supply"]) <= 366:
            raise InputError(f"Pharmacy claims, line {n}: days_supply must be a number from 1 to 366, not '{r['days_supply'][:20]}'.")
        tx.append((n, r["member_id"], r["rx_number"], when.isoformat(), drug, int(r["days_supply"]), kind))
    if not tx:
        raise InputError("Pharmacy claims: no fill for a known member and drug in this year. Check the files and the date.")
    if other_year:
        notes.append(f"{other_year} claim lines are from another year and were left out.")
    if later:
        notes.append(f"{later} claim lines are dated after today and were left out.")
    if unknown:
        notes.append(f"Not in these three measures, left out: {', '.join(sorted(unknown)[:8])}.")
    if strangers:
        notes.append(f"{len(strangers)} members have claims but are not in the members file. They were left out.")

    hospital: dict[str, list[tuple[date, date]]] = defaultdict(list)
    for n, r in rows(stays, "Hospital stays", ["member_id", "admitted", "discharged"]):
        a, b = day(r["admitted"], "Hospital stays", n), day(r["discharged"], "Hospital stays", n)
        if b < a:
            raise InputError(f"Hospital stays, line {n}: discharged before admitted.")
        hospital[r["member_id"]].append((a, b))

    excluded = {claim[:2]: drug for claim, drug in paid_other.items()}
    db = sqlite3.connect(":memory:")
    try:
        db.execute("CREATE TABLE tx (line INTEGER PRIMARY KEY, member_id, rx_number, fill_date, drug, days_supply INTEGER, type)")
        db.execute("CREATE INDEX tx_fill ON tx (member_id, rx_number, fill_date)")
        db.execute("CREATE TABLE drug_class (drug PRIMARY KEY, measure)")
        db.executemany("INSERT INTO drug_class VALUES (?, ?)", [(d, m) for m, ds in DRUGS.items() for d in ds])
        db.executemany("INSERT INTO tx VALUES (?, ?, ?, ?, ?, ?, ?)", tx)
        db.executescript(SQL)
        found = db.execute("SELECT member_id, measure, rx_number, drug, fill_date, days_supply, reversed FROM fills").fetchall()
    finally:
        db.close()

    courses: dict[tuple[str, str], Course] = {}
    for member, measure, rx, drug, when, supply, rev in found:
        c = courses.setdefault((member, measure), Course(
            member, measure, [], min(enrolled[member], date(year, 12, 31)), hospital.get(member, []), excluded.get((member, measure))))
        c.fills.append(Fill(rx, drug, date.fromisoformat(when), supply, bool(rev)))
    return list(courses.values()), notes


def client_numbers(text: str) -> dict[tuple[str, str], float]:
    out = {}
    for n, r in rows(text, "Client report", ["member_id", "measure", "pdc"]):
        try:
            v = float(r["pdc"].rstrip("%"))
        except ValueError:
            raise InputError(f"Client report, line {n}: '{r['pdc'][:20]}' is not a percentage.") from None
        if r["measure"] not in MEASURES:
            raise InputError(f"Client report, line {n}: measure must be one of {', '.join(MEASURES)}.")
        if not 0 <= v <= 100:
            raise InputError(f"Client report, line {n}: {v:g} is not between 0 and 100.")
        out[r["member_id"], r["measure"]] = v
    return out
