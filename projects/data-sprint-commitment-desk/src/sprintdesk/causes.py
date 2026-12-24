"""Finds where each bad night started. The on-call log names the table that looked wrong, which is rarely the cause."""
import json
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path

import duckdb

from .inputs import Graph, Runs

SLOW_MINUTES = 10  # a task has to run this much over its usual time before it is blamed for a delay
SQL = Path(__file__).with_name("nights.sql").read_text()


@dataclass
class Incident:
    night: date
    how: str  # failed, slow or healed
    logged: list[dict] = field(default_factory=list)
    late: list[str] = field(default_factory=list)


@dataclass
class Cause:
    task: str
    logged_as: Counter = field(default_factory=Counter)
    handlers: Counter = field(default_factory=Counter)
    by_night: Counter = field(default_factory=Counter)
    late: Counter = field(default_factory=Counter)
    incidents: list[Incident] = field(default_factory=list)

    @property
    def hours(self) -> float:
        return sum(self.handlers.values())


@dataclass
class Findings:
    causes: dict[str, Cause]
    unexplained: Counter
    unexplained_by_night: Counter
    unexplained_late: Counter
    healed: Counter
    first: date
    last: date
    nights: dict[date, dict[str, dict]]
    log_first: date | None = None
    outside: float = 0  # hours logged before the first or after the last night of the run history


def summarise(runs: Runs) -> dict[date, dict[str, dict]]:
    rows = json.dumps(runs.tries, default=lambda v: v.isoformat())
    with duckdb.connect(config={"memory_limit": "96MB", "threads": 1}) as db:
        cur = db.execute(SQL, [rows])
        names = [c[0] for c in cur.description]
        nights = defaultdict(dict)
        for r in cur.fetchall():
            row = dict(zip(names, r, strict=True))
            nights[row["night"]][row["task"]] = row
    return dict(nights)


def critical_path(graph: Graph, night: dict[str, dict], task: str) -> list[str]:
    """What the task was really waiting for: from each step, back to the input that arrived last."""
    path = [task]
    while True:
        up = [p for p in graph.parents[path[-1]] if p in night and night[p]["ended"]]
        if not up:
            return path
        path.append(max(up, key=lambda p: (night[p]["ended"], p)))


def trace(graph: Graph, night: dict[str, dict], task: str) -> tuple[list[str], str]:
    """The tasks a symptom comes from, and how they went wrong."""
    if task not in night:
        return [], ""
    line = {t for t in graph.ancestors(task) | {task} if t in night}

    def first(group: set[str]) -> list[str]:
        return sorted(t for t in group if not graph.ancestors(t) & group)

    if broke := {t for t in line if night[t]["broke"]}:
        return first(broke), "failed"
    path = critical_path(graph, night, task)
    over = {t: (night[t]["minutes"] or 0) - (night[t]["usual_minutes"] or 0) for t in path}
    slowest = max(path, key=lambda t: over[t])
    if over[slowest] >= SLOW_MINUTES:
        return [slowest], "slow"
    if healed := {t for t in line if night[t]["failures"]}:
        return first(healed), "healed"
    return [], ""


def find_causes(graph: Graph, runs: Runs, oncall: list[dict]) -> Findings:
    nights = summarise(runs)
    causes: dict[str, Cause] = {}
    found = Findings(causes, Counter(), Counter(), Counter(), Counter(), min(nights), max(nights), nights)
    incidents: dict[tuple[str, date], Incident] = {}

    def incident(task: str, night: date, how: str) -> Incident:
        cause = causes.setdefault(task, Cause(task))
        if (task, night) not in incidents:
            incidents[task, night] = Incident(night, how)
            cause.incidents.append(incidents[task, night])
        return incidents[task, night]

    for entry in oncall:
        if not found.first <= entry["night"] <= found.last:
            found.outside += entry["hours"]
            continue
        found.log_first = min(found.log_first or entry["night"], entry["night"])
        name = graph.match(entry["task"])
        roots, how = trace(graph, nights.get(entry["night"], {}), name) if name else ([], "")
        if not roots:
            found.unexplained[entry["engineer"]] += entry["hours"]
            found.unexplained_by_night[entry["night"]] += entry["hours"]
        for root in roots:
            share = entry["hours"] / len(roots)
            incident(root, entry["night"], how).logged.append(entry | {"hours": share})
            causes[root].logged_as[name] += share
            causes[root].handlers[entry["engineer"]] += share
            causes[root].by_night[entry["night"]] += share

    for day, night in nights.items():
        for task, row in night.items():
            if row["failures"] and not row["broke"] and row["state"] == "success":
                found.healed[task] += 1
        for d in graph.deliveries:
            inputs = [p for p in d.parents if p in night]
            if not inputs or not _late(night, inputs, datetime.combine(day, d.deadline)):
                continue
            last = max(inputs, key=lambda p: (night[p]["state"] != "success", night[p]["ended"] or datetime.min, p))
            roots, how = trace(graph, night, last)
            if not roots:
                found.unexplained_late[d.name] += 1
            for root in roots:
                causes.setdefault(root, Cause(root)).late[d.name] += 1 / len(roots)
                incident(root, day, how).late.append(d.label)
    for c in causes.values():
        c.incidents.sort(key=lambda i: i.night)
    return found


def _late(night: dict[str, dict], inputs: list[str], deadline: datetime) -> bool:
    return any(night[p]["state"] != "success" or night[p]["ended"] > deadline for p in inputs)
