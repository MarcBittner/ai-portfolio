"""Reads a run log and a case list as CSV. Every fault names its line, because people paste these by hand."""
import csv
import io
import math
from dataclasses import dataclass

MAX_ROWS, MAX_CASES, MAX_APPROACHES, MAX_TEXT = 12_000, 1_000, 8, 1_500
OUTCOMES = ("right", "wrong", "critical", "dropped")


class BadInput(ValueError):
    pass


@dataclass(frozen=True)
class Run:
    approach: str
    case: str
    run: str
    group: str
    outcome: str
    cost: float
    seconds: float | None
    trace: str


@dataclass(frozen=True)
class Case:
    case: str
    tuning: bool
    text: str


def _table(text: str, what: str, needed: tuple[str, ...]) -> list[tuple[int, dict[str, str]]]:
    text = text.lstrip("\ufeff")
    if not text.strip():
        raise BadInput(f"The {what} is empty.")
    first = text.lstrip().splitlines()[0]
    reader = csv.reader(io.StringIO(text), delimiter=max(",;\t", key=first.count))
    try:
        table = [(reader.line_num, r) for r in reader if any(c.strip() for c in r)]
    except csv.Error as e:
        raise BadInput(f"The {what}, line {reader.line_num}: this is not readable CSV.") from e
    head = [h.strip().lower() for h in table[0][1]]
    missing = [n for n in needed if n not in head]
    if missing:
        raise BadInput(f"The {what} needs a column called {missing[0]}. Its first line must name the columns.")
    return [(n, {h: c.strip() for h, c in zip(head, r, strict=False)}) for n, r in table[1:]]


def _number(value: str, name: str, line: int) -> float:
    try:
        x = float(value.replace(",", "."))
    except ValueError:
        x = math.nan
    if not (0 <= x < 1e7):
        raise BadInput(f"The run log, line {line}: {name} must be a number from 0 up, not \"{value[:20]}\".")
    return x


def read_runs(text: str) -> list[Run]:
    out, seen, group_of, names = [], set(), {}, {}
    for line, r in _table(text, "run log", ("approach", "case", "outcome")):
        if len(out) >= MAX_ROWS:
            raise BadInput(f"The run log is too long. This page takes up to {MAX_ROWS:,} runs.")
        name, case, outcome = r["approach"][:60], r.get("case", "")[:60], r.get("outcome", "").lower()
        if not name or not case:
            raise BadInput(f"The run log, line {line}: approach and case must both be filled in.")
        if outcome not in OUTCOMES:
            raise BadInput(f"The run log, line {line}: outcome must be right, wrong, critical or dropped, "
                           f"not \"{outcome[:20]}\".")
        group, run = r.get("group", "")[:60] or case, r.get("run", "")[:20] or "1"
        if (name, case, run) in seen:
            raise BadInput(f"The run log, line {line}: {name} already has run {run} of case {case}. Number the repeats.")
        if group_of.setdefault(case, group) != group:
            raise BadInput(f"The run log, line {line}: case {case} is in group {group_of[case]} above and {group} here.")
        seen.add((name, case, run))
        names[name] = 1
        seconds = r.get("seconds", "")
        out.append(Run(name, case, run, group, outcome, _number(r.get("cost") or "0", "cost", line),
                       _number(seconds, "seconds", line) if seconds else None, r.get("trace", "")[:300]))
        if len(names) > MAX_APPROACHES:
            raise BadInput(f"The run log has more than {MAX_APPROACHES} approaches. Compare up to {MAX_APPROACHES} at once.")
    if not out:
        raise BadInput("The run log has no runs below its first line.")
    if len(group_of) > MAX_CASES:
        raise BadInput(f"The run log has more than {MAX_CASES:,} cases. This page takes up to {MAX_CASES:,}.")
    return out


def read_cases(text: str) -> list[Case]:
    if not text.strip():
        return []
    out, seen = [], set()
    for line, r in _table(text, "case list", ("case", "used_for", "text")):
        use, case = r.get("used_for", "").lower(), r["case"][:60]
        if use not in ("test", "tuning"):
            raise BadInput(f"The case list, line {line}: used_for must be test or tuning, not \"{use[:20]}\".")
        if not case or case in seen:
            raise BadInput(f"The case list, line {line}: each case needs a name of its own.")
        if len(out) >= MAX_CASES:
            raise BadInput(f"The case list has more than {MAX_CASES:,} cases. This page takes up to {MAX_CASES:,}.")
        seen.add(case)
        out.append(Case(case, use == "tuning", r.get("text", "")[:MAX_TEXT]))
    return out
