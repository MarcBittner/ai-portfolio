"""A past campaign: the runs the team made, week by week, and what was published about them."""

import csv
import datetime as dt
import io
import json
import math
from dataclasses import dataclass, field, replace
from functools import cached_property, lru_cache
from pathlib import Path

HERE = Path(__file__).parent / "data"
MAX_RUNS, MAX_WEEKS = 200, 20


class BadInput(ValueError):
    """The text is shown to the visitor."""


@dataclass(frozen=True)
class Run:
    id: str
    week: int
    settings: tuple[float, ...]
    result: float | None  # None: the device failed and gave no number
    kept: float | None = None


@dataclass(frozen=True)
class Note:
    """One statement from a paper or a report: good runs lie between low and high."""

    id: str
    title: str
    published: dt.date
    factor: str
    low: float
    high: float
    text: str


@dataclass(frozen=True)
class Objective:
    target: float
    kept: float | None = None

    def allows(self, run: Run) -> bool:
        return run.result is not None and (self.kept is None or (run.kept is not None and run.kept >= self.kept))

    def reached(self, run: Run) -> bool:
        return self.allows(run) and run.result >= self.target


@dataclass(frozen=True)
class Campaign:
    id: str
    title: str
    start: dt.date
    factors: tuple[str, ...]
    runs: tuple[Run, ...]
    objective: Objective
    notes: tuple[Note, ...] = ()
    names: dict[str, str] = field(default_factory=dict)
    result_name: str = "result"
    kept_name: str = "kept"

    @cached_property
    def weeks(self) -> list[list[str]]:
        last = max(r.week for r in self.runs)
        found = [[r.id for r in self.runs if r.week == w] for w in range(1, last + 1)]
        return [w for w in found if w]

    @property
    def batch(self) -> int:
        return max(1, round(sum(map(len, self.weeks)) / len(self.weeks)))

    @cached_property
    def by_id(self) -> dict[str, Run]:
        return {r.id: r for r in self.runs}

    @cached_property
    def ranges(self) -> list[tuple[float, float]]:
        return [(min(c), max(c)) for c in zip(*(r.settings for r in self.runs), strict=True)]

    @property
    def has_kept(self) -> bool:
        return any(r.kept is not None for r in self.runs)

    def decision_day(self, week: int) -> dt.date:
        """The day on which the runs of this week were chosen."""
        return self.start + dt.timedelta(days=7 * (week - 1))


def _number(text: str, line: int, column: str) -> float:
    try:
        value = float(text)
    except ValueError:
        raise BadInput(f"Line {line}: {column} is “{text[:30]}”, not a number.") from None
    if not math.isfinite(value) or abs(value) > 1e9:
        raise BadInput(f"Line {line}: {column} is out of range.")
    return value


def read_runs(text: str) -> tuple[tuple[str, ...], tuple[Run, ...], str, str]:
    """Columns: run, week, two to six settings, result, and as a second limit kept (may be left out)."""
    if "\0" in text:
        raise BadInput("This is not a text file.")
    try:
        rows = [(n, r) for n, r in enumerate(csv.reader(io.StringIO(text.lstrip("\ufeff").strip())), 1) if any(c.strip() for c in r)]
    except csv.Error as e:
        raise BadInput(f"The CSV cannot be read: {e}.") from None
    if not rows:
        raise BadInput("Paste the runs of a finished campaign first.")
    head = [c.strip() for c in rows[0][1]]
    missing = [c for c in ("run", "week", "result") if c not in head]
    if missing:
        raise BadInput(f"The first line has no column {' and no column '.join(missing)}.")
    if len(set(head)) != len(head) or "" in head:
        raise BadInput("Each column needs a name of its own.")
    factors = tuple(c for c in head if c not in ("run", "week", "result", "kept"))
    if not 2 <= len(factors) <= 6:
        raise BadInput(f"The file has {len(factors)} setting columns. The replay needs 2 to 6.")
    if any(len(f) > 40 for f in factors):
        raise BadInput("A column name is longer than 40 characters.")
    runs, seen = [], set()
    for n, raw in rows[1:]:
        if len(raw) != len(head):
            raise BadInput(f"Line {n} has {len(raw)} fields, the first line has {len(head)}.")
        row = {k: v.strip() for k, v in zip(head, raw, strict=True)}
        if not row["run"] or len(row["run"]) > 30 or row["run"] in seen:
            raise BadInput(f"Line {n}: the run name is empty, too long or used twice.")
        seen.add(row["run"])
        week = _number(row["week"], n, "week")
        if week != int(week) or not 1 <= week <= MAX_WEEKS:
            raise BadInput(f"Line {n}: week must be a whole number from 1 to {MAX_WEEKS}.")
        result = _number(row["result"], n, "result") if row["result"] else None
        kept = _number(row["kept"], n, "kept") if row.get("kept") else None
        runs.append(Run(row["run"], int(week), tuple(_number(row[f], n, f) for f in factors), result, kept))
        if len(runs) > MAX_RUNS:
            raise BadInput(f"The replay takes at most {MAX_RUNS} runs.")
    if len({r.week for r in runs}) < 3 or len(runs) < 12:
        raise BadInput("The replay needs at least 12 runs in at least 3 weeks.")
    first = min(r.week for r in runs)
    if sum(r.result is not None for r in runs if r.week == first) < 3:
        raise BadInput("The first week needs at least 3 runs with a result, because every planner starts from it.")
    return factors, tuple(runs), "result", "kept"


def own(text: str, target: float, kept: float | None) -> Campaign:
    factors, runs, *_ = read_runs(text)
    if kept is not None and not any(r.kept is not None for r in runs):
        raise BadInput("There is a second limit, but the file has no column kept.")
    return Campaign("own", "Your own campaign", dt.date(2026, 1, 5), factors, runs, Objective(target, kept), names={})


@lru_cache
def samples() -> dict[str, Campaign]:
    out = {}
    for meta in json.loads((HERE / "campaigns.json").read_text(encoding="utf-8")):
        factors, runs, *_ = read_runs((HERE / f"{meta['id']}.csv").read_text(encoding="utf-8"))
        notes = tuple(Note(**{**n, "published": dt.date.fromisoformat(n["published"])}) for n in meta["notes"])
        out[meta["id"]] = Campaign(meta["id"], meta["title"], dt.date.fromisoformat(meta["start"]), factors, runs,
                                   Objective(**meta["objective"]), notes, meta["names"], "efficiency", "kept after heat")
    return out


def with_objective(c: Campaign, target: float, kept: float | None) -> Campaign:
    if kept is not None and not c.has_kept:
        raise BadInput("This campaign has no second measurement to set a limit on.")
    return replace(c, objective=Objective(target, kept))
