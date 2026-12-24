"""Reads the two tables a visitor may bring: the gateway log and the list of bets."""
import csv
import io
import math
from collections import Counter
from dataclasses import dataclass, field

from pydantic import ValidationError

from .models import MAX_BETS, SKILLS, Bet, Review

LOG_COLUMNS = ("week", "bet", "person", "result", "cost_usd")
MAX_ROWS = 20_000
PLAIN = ["id", "name", "function", "stage", "hub", "asks", "bar", "claimed", "owner", "value_per_case", "cases_per_year",
         "invoice", "invited"]
LISTS = ["squad_logins", "missing"]
FLAGS = ["extension_used", "in_region_only"]
BET_COLUMNS = [*PLAIN, *LISTS, *FLAGS, *(f"squad_{s}" for s in SKILLS), *(f"needs_{s}" for s in SKILLS)]


class BadTable(ValueError):
    pass


@dataclass
class Usage:
    outside: Counter = field(default_factory=Counter)  # person -> cases
    kept: int = 0
    squad_cases: int = 0
    squad_kept: int = 0
    seen_cost: float = 0
    by_week: Counter = field(default_factory=Counter)
    active: set = field(default_factory=set)


def _rows(text: str, need, what: str):
    text = text.lstrip("\ufeff").strip()
    if not text:
        raise BadTable(f"The {what} is empty.")
    first = text.split("\n", 1)[0]
    reader = csv.DictReader(io.StringIO(text), delimiter="\t" if "\t" in first else ";" if ";" in first and "," not in first else ",")
    names = [(n or "").strip().lower() for n in reader.fieldnames or []]
    gone = [c for c in need if c not in names]
    if gone:
        raise BadTable(f"The {what} has no column {', '.join(gone)}. Its first line must name the columns.")
    if len(set(names)) != len(names):
        raise BadTable(f"The {what} names a column twice.")
    reader.fieldnames = names
    try:
        for row in reader:
            if None in row:
                raise BadTable(f"Line {reader.line_num} of the {what} has more cells than the first line.")
            yield reader.line_num, {k: (v or "").strip() for k, v in row.items()}
    except csv.Error as e:
        raise BadTable(f"Line {reader.line_num} of the {what} cannot be read: {e}.") from e


def read_log(q: Review) -> tuple[dict[str, Usage], int]:
    """Usage per bet, and the last week in the log."""
    usage = {b.id: Usage() for b in q.bets}
    squads = {b.id: {s.strip().casefold() for s in b.squad_logins} for b in q.bets}
    rows = []
    for line, r in _rows(q.log, LOG_COLUMNS, "log"):
        where = f"Line {line} of the log"
        if r["bet"] not in usage:
            raise BadTable(f"{where} names the bet {r['bet'][:40]!r}, which is not in the list of bets.")
        if not (r["week"].isdecimal() and 1 <= int(r["week"][:6]) <= 520):
            raise BadTable(f"{where}: the week must be a whole number from 1 to 520.")
        if not r["person"]:
            raise BadTable(f"{where} has no person.")
        if r["result"].lower() not in ("kept", "reworked"):
            raise BadTable(f"{where}: the result must be kept or reworked, not {r['result'][:40]!r}.")
        try:
            cost = float(r["cost_usd"])
        except ValueError:
            cost = -1
        if not (math.isfinite(cost) and 0 <= cost <= 1e6):
            raise BadTable(f"{where}: the cost must be a number of dollars, 0 or more.")
        rows.append((int(r["week"]), r["bet"], r["person"].casefold(), r["result"].lower() == "kept", cost))
        if len(rows) > MAX_ROWS:
            raise BadTable(f"The log has more than {MAX_ROWS:,} lines.")
    if not rows:
        raise BadTable("The log has a first line but no cases.")
    last = max(r[0] for r in rows)
    for week, bet, person, kept, cost in rows:
        u = usage[bet]
        u.seen_cost += cost
        if person in squads[bet]:
            u.squad_cases += 1
            u.squad_kept += kept
            continue
        u.outside[person] += 1
        u.kept += kept
        u.by_week[week] += 1
        if week > last - 2:
            u.active.add(person)
    return usage, last


def bets_to_csv(bets: list[Bet]) -> str:
    out = io.StringIO()
    w = csv.writer(out, lineterminator="\n")
    w.writerow(BET_COLUMNS)
    for b in bets:
        w.writerow([*(f"{v:.12g}" if isinstance(v := getattr(b, c), float) else v for c in PLAIN),
                    *("; ".join(getattr(b, c)) for c in LISTS), *("yes" if getattr(b, c) else "no" for c in FLAGS),
                    *(b.squad[s] for s in SKILLS), *(f"{b.needs[s]:.12g}" for s in SKILLS)])
    return out.getvalue()


def bets_from_csv(text: str, explain) -> list[Bet]:
    bets = []
    for line, r in _rows(text, BET_COLUMNS, "list of bets"):
        where = f"Line {line} of the list of bets"
        d = {c: r[c] for c in PLAIN}
        for c in ("stage", "hub", "asks"):
            d[c] = d[c].lower()
        d.update({c: [x.strip() for x in r[c].split(";") if x.strip()] for c in LISTS})
        for c in FLAGS:
            if r[c].lower() not in ("yes", "no", ""):
                raise BadTable(f"{where}: {c} must be yes or no.")
            d[c] = r[c].lower() == "yes"
        for part in ("squad", "needs"):
            d[part] = {s: r[f"{part}_{s}"] or 0 for s in SKILLS}
        try:
            bets.append(Bet(**d))
        except ValidationError as e:
            raise BadTable(f"{where}: {explain(e.errors()[0])}") from e
        if len(bets) > MAX_BETS:
            raise BadTable(f"One review holds at most {MAX_BETS} bets.")
    if not bets:
        raise BadTable("The list of bets has a first line but no bets.")
    if len({b.id for b in bets}) != len(bets):
        raise BadTable("Two bets have the same id.")
    return bets
