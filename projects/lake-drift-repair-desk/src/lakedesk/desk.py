"""A visitor's work is a list of steps kept in their browser. Each request replays it on a throwaway lake."""
import contextlib
import difflib
import json
import tempfile
from collections.abc import Iterator
from pathlib import Path

from . import batch, repair, sample
from .lake import LakeError, Table, footer, parse_terraform, readable

ORDER = {"silent": 0, "unfinished": 0, "loud": 1, "unseen": 2, "late": 3, "none": 4}


class Desk:
    def __init__(self, work: Path, lake: Path):
        self.tables = {n: Table.from_sample(work, lake, n) for n in sample.TABLES}

    def table(self, name: str) -> Table:
        if name not in self.tables:
            raise LakeError("There is no such table.")
        return self.tables[name]

    def apply(self, step: dict) -> dict | None:
        t, op, text = self.table(step["table"]), step["op"], step.get("text", "")
        if op == "repair":
            return repair.start(t, step.get("option", ""), step.get("mapping") or {}, step.get("stop_during"),
                                bool(step.get("allow_set_aside")))
        if op == "resume":
            return repair.resume(t)
        if op == "undo":
            return repair.undo(t)
        if t.journal():
            raise LakeError("A repair of this table is unfinished. Resume it first.")
        if op == "terraform":
            if parse_terraform(text).name != step["table"]:
                raise LakeError(f"This changes the table {step['table']}, so keep the name {step['table']}.")
            return t.write_tf(text)
        return t.land_rows(*batch.read(text, t.definition().types()))


@contextlib.contextmanager
def replay(steps: list[dict], lake: Path) -> Iterator[Desk]:
    with tempfile.TemporaryDirectory(prefix="desk-") as tmp:
        desk = Desk(Path(tmp), lake)
        for i, step in enumerate(steps, 1):
            try:
                desk.apply(step)
            except LakeError as e:
                raise LakeError(str(e) if i == len(steps) else f"Step {i} no longer works: {e}") from e
        yield desk


def _is(names: list[str]) -> str:
    return "is" if len(names) == 1 else "are"


def status(t: Table) -> dict:
    """What the monitor says about the table, and beside it what its readers get."""
    d, drift, hours = t.definition(), t.drift(), t.hours_old()
    late = hours > d.freshness_hours
    kind = drift["kind"]
    lost = sorted({c for r in drift["runs"].values() for c in r["missing"]})
    clash = sorted({c for r in drift["runs"].values() for c in r["clash"]})
    extra = sorted({c for r in drift["runs"].values() for c in r["extra"]})
    undo = t.root / "undo.json"
    held = undo.exists() and json.loads(undo.read_text())["option"] == "hold"
    total = len(t.pointer())

    def runs_with(part):
        return sum(bool(r[part]) for r in drift["runs"].values())
    if t.journal():
        done = sum(f["state"] == "done" for f in t.journal()["files"])
        kind = "unfinished"
        text = f"Repair stopped after {done} of {len(t.journal()['files'])} files. Readers still see the old files."
    elif kind == "silent":
        text = f"No error, but {', '.join(lost)} {_is(lost)} gone from {runs_with('missing')} of {total} runs, so readers get empty values."
    elif drift["unknown"]:
        kind, text = "loud", f"Queries read {', '.join(drift['unknown'])}, which the table does not have."
    elif kind == "loud":
        text = f"{', '.join(clash)} changed type in {runs_with('clash')} of {total} runs. Queries that read it stop."
    elif held:
        kind, text = "late", "The drifted runs are held back until the source is fixed. Readers get the other runs."
    elif late:
        kind, text = "late", "What arrived fits the table. The next run has not come. Nothing here to repair."
    elif kind == "unseen":
        text = f"Queries still work. {', '.join(extra)} {_is(extra)} new and cannot be queried yet."
    else:
        text = "The files and the table agree."
    return {"name": d.name, "kind": kind, "text": text, "hours_old": round(hours, 1),
            "fresh_limit": d.freshness_hours, "late": late, "held": held, "runs": total,
            "monitor": f"Late: {hours:.1f} h old, limit {d.freshness_hours:g} h" if late
            else f"Job succeeded, {hours:.1f} h old"}


def grid(t: Table) -> dict:
    """Columns against runs: what each run's files hold for each column of the table, then the new columns."""
    want, pointer = t.definition().types(), t.pointer()
    shapes = {run: {c: ty for p in paths for c, ty in footer(p).items()} for run, paths in pointer.items()}
    names = list(want) + sorted({c for s in shapes.values() for c in s} - want.keys())
    first = {c: min(r for r in shapes if c in shapes[r]) for c in names if any(c in s for s in shapes.values())}

    def cell(run, c):
        ty = shapes[run].get(c)
        if ty is None:
            state = "blank" if c not in want or run < first.get(c, "") else "missing"
        else:
            state = "new" if c not in want else "ok" if readable(ty, want[c]) else "clash"
        return {"state": state, "type": ty}
    return {"runs": list(shapes), "columns": [
        {"name": c, "type": want.get(c), "cells": [cell(r, c) for r in shapes]} for c in names]}


def detail(desk: Desk, name: str, lake: Path) -> dict:
    t = desk.table(name)
    j = t.journal()
    first = sample_tf(lake, name)
    missing, clash, extra = repair.shape(t)
    clean = [r for r in t.pointer() if r not in t.drift()["runs"]]
    good = repair.only_runs(t, clean) if clean and t.drift()["hit"] else None
    rule = t.rule()
    diff = "".join(difflib.unified_diff(first.splitlines(True), t.tf().splitlines(True),
                                        f"a/tables/{name}.tf", f"b/tables/{name}.tf"))
    if rule:
        diff += "".join(difflib.unified_diff([], rule.splitlines(True), "/dev/null", f"b/landing/{name}.yaml"))
    return {
        "name": name, "title": sample.TABLES[name]["title"], "status": status(t), "drift": t.drift(), "grid": grid(t),
        "queries": [{"title": q, "sql": sql, "result": t.query(q), "last_good": good and good.query(q)}
                    for q, sql in t.queries.items()], "good_run": good and max(good.pointer()),
        "terraform": t.tf(), "rule": rule, "diff": diff, "missing": missing, "clash": clash, "extra": extra,
        "journal": j and {"files": [{k: f.get(k) for k in ("run", "to", "state", "rows")} for f in j["files"]]},
        "set_aside": t.set_aside(), "can_undo": repair.can_undo(t),
    }


def sample_tf(lake: Path, name: str) -> str:
    return (lake / name / "table.tf").read_text()


def view(desk: Desk, name: str, lake: Path) -> dict:
    queue = sorted((status(t) for t in desk.tables.values()), key=lambda s: ORDER[s["kind"]])
    return {"now": sample.NOW.isoformat(sep=" ", timespec="minutes"), "queue": queue,
            "detail": detail(desk, name, lake)}


def safe_steps(desk: Desk) -> list[dict]:
    """The repairs that may run without a person: a change to the table that only adds columns."""
    out = []
    for name, t in desk.tables.items():
        if t.journal() or t.drift()["kind"] != "unseen":
            continue
        advice = repair.trials(t, {})["advice"]
        if advice and advice["alone"]:
            out.append({"op": "repair", "table": name, "option": advice["option"], "mapping": {}})
    return out

