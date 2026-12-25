"""The portfolio as one CSV table: a row per bet, the same columns in and out."""

from __future__ import annotations

import csv
import io
import re

from pydantic import ValidationError

from .models import SKILLS, Bet, Evidence, People, Portfolio
from .reader import read_by_rules

PEOPLE = [f"{part}_{s}" for part in ("build", "run", "trial") for s in SKILLS]
EVIDENCE = list(Evidence.model_fields)
PLAIN = ["name", "process", "asks", "hub", "data", "benefit_k", "uses_per_month", "cost_per_use", "metric", "better",
         "target_pct", "extension_used", "months"]
COLUMNS = [*PLAIN, *PEOPLE, "needs", *EVIDENCE, "update"]
REQUIRED = ["name", "asks", "hub", "benefit_k", "target_pct", "months", "build_eng"]
YES = {"yes": True, "true": True, "1": True, "no": False, "false": False, "0": False}
FORMULA = ("=", "+", "-", "@", "\t")


class BadTable(ValueError):
    pass


def slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:40] or "bet"


def _cell(value: object) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return "yes" if value else "no"
    if isinstance(value, float) and value == int(value):
        return str(int(value))
    text = str(value)
    # A spreadsheet would run a cell that begins like this as a formula.
    return "'" + text if isinstance(value, str) and text.startswith(FORMULA) else text


def to_csv(f: Portfolio) -> str:
    out = io.StringIO()
    w = csv.DictWriter(out, COLUMNS, lineterminator="\n")
    w.writeheader()
    names = {s.id: s.name for s in f.services}
    for b in f.bets:
        row = {k: getattr(b, k) for k in [*PLAIN, "update"]} | b.evidence.model_dump()
        row |= {f"{part}_{s}": getattr(getattr(b, part), s) for part in ("build", "run", "trial") for s in SKILLS}
        row["needs"] = "; ".join(names[n] for n in b.needs)
        w.writerow({k: _cell(v) for k, v in row.items()})
    return out.getvalue()


def _bet(raw: dict[str, str], services: dict[str, str], page: dict[str, Bet]) -> Bet:
    row = {k: v for k, v in raw.items() if v != ""}
    for k in ("extension_used", "owner_signed", "on_gateway"):
        if k in row:
            if row[k].lower() not in YES:
                raise BadTable(f"{k} must be yes or no, not '{row[k][:30]}'")
            row[k] = YES[row[k].lower()]
    needs = []
    for n in filter(None, (x.strip() for x in str(row.pop("needs", "")).split(";"))):
        if n.lower() not in services:
            raise BadTable(f"needs names '{n[:60]}', which is not a shared service on this page")
        needs.append(services[n.lower()])
    for k in ("asks", "better"):
        if k in row:
            row[k] = row[k].lower()
    for k in ("hub", "data"):
        if k in row:
            row[k] = "any" if row[k].lower() == "any" else row[k].capitalize()
    evidence = {k: row.pop(k) for k in EVIDENCE if k in row}
    if row.get("update") and (not evidence or _only_the_update_changed(row, evidence, page)):
        evidence = read_by_rules(row["update"]).evidence
    parts = {p: People(**{s: row.pop(f"{p}_{s}") for s in SKILLS if f"{p}_{s}" in row}) for p in ("build", "run")}
    trial = {s: row.pop(f"trial_{s}") for s in SKILLS if f"trial_{s}" in row}
    if trial:
        parts["trial"] = People(**trial)
    return Bet(**row, **parts, id=slug(row["name"]), needs=needs, evidence=Evidence(**evidence))


def _only_the_update_changed(row: dict, evidence: dict, page: dict[str, Bet]) -> bool:
    """The evidence cells still hold what the page read from the old update, so the new one has to be read."""
    old = page.get(row["name"])
    return old is not None and row["update"] != old.update.strip() and Evidence(**evidence) == old.evidence


def plain_error(e: ValidationError) -> str:
    first = e.errors(include_url=False, include_context=False)[0]
    msg = first["msg"].removeprefix("Value error, ")
    where = " ".join(str(x) for x in first["loc"] if not isinstance(x, int))
    return f"{where}: {msg}" if where else msg


def from_csv(text: str, f: Portfolio) -> Portfolio:
    """The bets of the table, with the services, teams and rules of the page."""
    text = text.lstrip("\ufeff")
    first = text.split("\n", 1)[0]
    sep = max(",;\t", key=first.count)
    reader = csv.DictReader(io.StringIO(text), delimiter=sep, strict=True)
    try:
        head = [str(h or "").strip().lower() for h in (reader.fieldnames or [])]
        missing = [c for c in REQUIRED if c not in head]
        if missing:
            raise BadTable("The first line must name the columns. Missing: " + ", ".join(missing) + ".")
        unknown = [h for h in head if h and h not in COLUMNS]
        if unknown:
            raise BadTable("Unknown column: " + ", ".join(h[:30] for h in unknown[:5]) + ".")
        if len(head) != len(set(head)):
            raise BadTable("A column is named twice.")
        reader.fieldnames = head
        services = {k.lower(): s.id for s in f.services for k in (s.name, s.id)}
        page = {b.name: b for b in f.bets}
        bets: list[Bet] = []
        for raw in reader:
            line = reader.line_num
            if None in raw or None in raw.values():
                raise BadTable(f"Line {line} does not have {len(head)} cells.")
            clean = {k: v.strip() for k, v in raw.items() if k}
            clean = {k: v[1:] if v.startswith("'") and v[1:].startswith(FORMULA) else v for k, v in clean.items()}
            if not any(clean.values()):
                continue
            blank = [c for c in REQUIRED if not clean[c]]
            if blank:
                raise BadTable(f"Line {line}: {', '.join(blank)} is empty.")
            try:
                bets.append(_bet(clean, services, page))
            except ValidationError as e:
                raise BadTable(f"Line {line}, {plain_error(e)}.") from e
            except BadTable as e:
                raise BadTable(f"Line {line}, {e}.") from e
    except csv.Error as e:
        raise BadTable(f"This is not a readable CSV table ({e}).") from e
    if not bets:
        raise BadTable("The table has no bets below its first line.")
    try:
        return Portfolio(bets=bets, services=f.services, teams=f.teams, rules=f.rules, hire_month=f.hire_month)
    except ValidationError as e:
        raise BadTable(plain_error(e) + ".") from e
