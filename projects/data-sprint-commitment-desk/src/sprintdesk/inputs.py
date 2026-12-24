"""Reads the files the team already has: the dbt manifest, the Airflow run export, the on-call log, closed tickets."""
import csv
import io
import math
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime, time
from graphlib import CycleError, TopologicalSorter
from statistics import median

MAX_ROWS = 20_000
STATES = {"success", "failed", "upstream_failed", "skipped", "up_for_retry"}


class InputError(ValueError):
    """Something in a visitor's file or form that they can put right."""


@dataclass
class Delivery:
    name: str
    label: str
    parents: list[str]
    deadline: time
    late_cost: float


@dataclass
class Graph:
    parents: dict[str, list[str]]  # Airflow task -> tasks it reads from
    deliveries: list[Delivery] = field(default_factory=list)

    def ancestors(self, task: str) -> set[str]:
        seen, todo = set(), list(self.parents.get(task, []))
        while todo:
            t = todo.pop()
            if t not in seen:
                seen.add(t)
                todo += self.parents[t]
        return seen

    def match(self, task: str) -> str | None:
        """Cosmos and similar tools name a task after its model plus a step, such as dbt.fct_leads.run."""
        for part in [task, *reversed(task.split("."))]:
            for name in (part, part.removesuffix("_run")):
                if name in self.parents:
                    return name
        return None


@dataclass
class Runs:
    tries: list[dict]
    ignored: int


def _meta(node: dict) -> dict:
    return (node.get("meta") or {}) | ((node.get("config") or {}).get("meta") or {})


def parse_manifest(manifest: dict) -> Graph:
    if not isinstance(manifest, dict) or not isinstance(manifest.get("nodes"), dict):
        raise InputError("The manifest has no nodes. Use target/manifest.json from a dbt run.")
    try:
        return _graph(manifest)
    except (AttributeError, KeyError, TypeError) as e:
        raise InputError(f"The manifest does not have the shape dbt writes ({type(e).__name__}: {e}).") from e


def _graph(manifest: dict) -> Graph:
    nodes = {k: n for k, n in manifest["nodes"].items() if n.get("resource_type") in ("model", "seed", "snapshot")}
    nodes |= manifest.get("sources") or {}
    task = {k: str(_meta(n).get("airflow_task") or n["name"]) for k, n in nodes.items()}

    def up(node: dict) -> list[str]:
        return list(dict.fromkeys(task[p] for p in (node.get("depends_on") or {}).get("nodes", []) if p in task))

    # Two sources loaded by one task become one step.
    parents: dict[str, list[str]] = {t: [] for t in task.values()}
    for k, n in nodes.items():
        parents[task[k]] += [p for p in up(n) if p not in parents[task[k]]]
    graph = Graph(parents)
    try:
        TopologicalSorter(parents).prepare()
    except CycleError as e:
        raise InputError(f"The manifest has a loop: {' to '.join(e.args[1][:4])}.") from e
    for e in (manifest.get("exposures") or {}).values():
        meta = _meta(e)
        if not meta.get("deadline"):
            continue
        try:
            deadline, cost = time.fromisoformat(str(meta["deadline"])), float(meta.get("late_cost", 0))
            if not 0 <= cost < 1e9 or deadline.tzinfo:
                raise ValueError
        except ValueError:
            raise InputError(f"Exposure {e['name']}: deadline must be HH:MM and late_cost a positive number.") from None
        graph.deliveries.append(Delivery(e["name"], e.get("label") or e["name"], up(e), deadline, cost))
    if not graph.deliveries:
        raise InputError("No exposure in the manifest has meta.deadline, so nothing can be called late.")
    return graph


def _rows(text: str, what: str, columns: list[str]):
    reader = csv.DictReader(io.StringIO(text.lstrip("\ufeff")))
    missing = [c for c in columns if c not in (reader.fieldnames or [])]
    if missing:
        raise InputError(f"{what}: missing column {', '.join(missing)}.")
    try:
        for n, row in enumerate(reader, 2):
            if n > MAX_ROWS:
                raise InputError(f"{what}: more than {MAX_ROWS} rows. Export the last six weeks.")
            yield n, {c: (row[c] or "").strip() for c in columns}
    except csv.Error as e:
        raise InputError(f"{what}: not a readable CSV file ({e}).") from e


def _value(kind, text: str, what: str, line: int, column: str):
    try:
        v = kind(text)
        if isinstance(v, (int, float)) and not (math.isfinite(v) and 0 <= v < 10_000):
            raise ValueError
        return v
    except (ValueError, OverflowError):
        raise InputError(f"{what}, line {line}: {column} cannot be read from '{text[:40]}'.") from None


def _day(text: str) -> date:
    return datetime.fromisoformat(text).date()


def _moment(text: str) -> datetime | None:
    # Airflow exports UTC with an offset; deadlines are read in the same clock.
    return datetime.fromisoformat(text).replace(tzinfo=None) if text else None


def parse_runs(text: str, graph: Graph) -> Runs:
    what = "Run history"
    columns = ["logical_date", "task_id", "try_number", "max_tries", "state", "start_date", "end_date"]
    tries, seen, ignored = [], set(), 0
    for n, r in _rows(text, what, columns):
        task = graph.match(r["task_id"])
        night = _value(_day, r["logical_date"], what, n, "logical_date")
        if task is None:
            ignored += 1
            continue
        if r["state"] not in STATES:
            raise InputError(f"{what}, line {n}: state '{r['state'][:30]}' is not one of {', '.join(sorted(STATES))}.")
        t = {"night": night, "task": task,
             "try": _value(int, r["try_number"], what, n, "try_number"),
             "retries": _value(int, r["max_tries"], what, n, "max_tries"),
             "state": "failed" if r["state"] == "up_for_retry" else r["state"],
             "start": _value(_moment, r["start_date"], what, n, "start_date"),
             "end": _value(_moment, r["end_date"], what, n, "end_date")}
        if t["state"] == "success" and not (t["start"] and t["end"] and t["start"] <= t["end"]):
            raise InputError(f"{what}, line {n}: a successful try needs a start_date and a later end_date.")
        key = (night, task, t["try"])
        if key in seen:
            raise InputError(f"{what}, line {n}: more than one run of {task} on {night}. This desk reads daily loads.")
        seen.add(key)
        tries.append(t)
    if not tries:
        raise InputError(f"{what}: no row names a task that is in the manifest.")
    return Runs(tries, ignored)


def parse_oncall(text: str) -> list[dict]:
    what = "On-call log"
    out = []
    for n, r in _rows(text, what, ["run_date", "task", "engineer", "hours"]):
        if not r["engineer"] or not r["task"]:
            raise InputError(f"{what}, line {n}: task and engineer are both needed.")
        out.append({"night": _value(_day, r["run_date"], what, n, "run_date"), "task": r["task"],
                    "engineer": r["engineer"], "hours": _value(float, r["hours"], what, n, "hours")})
    return out


def parse_closed(text: str) -> dict[str, list[float]]:
    """Actual over estimate for each closed ticket, by skill."""
    what = "Closed tickets"
    ratios = defaultdict(list)
    for n, r in _rows(text, what, ["skill", "estimate_hours", "actual_hours"]):
        est = _value(float, r["estimate_hours"], what, n, "estimate_hours")
        if est == 0:
            raise InputError(f"{what}, line {n}: estimate_hours is 0.")
        ratios[r["skill"].casefold()].append(_value(float, r["actual_hours"], what, n, "actual_hours") / est)
    return dict(ratios)


def overrun(ratios: dict[str, list[float]], skill: str) -> float:
    """The usual overrun for this kind of work. Fewer than three tickets is a story, not a rate."""
    own = ratios.get(skill, [])
    if len(own) < 3:
        own = [x for r in ratios.values() for x in r]
    return median(own) if len(own) >= 3 else 1.0
