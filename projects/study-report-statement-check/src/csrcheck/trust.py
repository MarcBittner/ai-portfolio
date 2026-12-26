"""How far the check can be trusted: labelled sentences, and what happens when a cited cell changes by one digit."""

import json
from dataclasses import replace
from decimal import Decimal
from functools import cache
from pathlib import Path

from .check import Reader, check
from .read import sentences
from .tables import Cell, Tables, parse

DATA = Path(__file__).parent / "data"
MAX_CELLS = 200


@cache
def labelled() -> dict:
    """The sentences were written and labelled by hand, for the sample tables."""
    tables = parse((DATA / "tables.csv").read_text())
    rows, slips, fresh = {}, [], {"faulty": 0, "passed": 0}
    for case in json.loads((DATA / "cases.json").read_text()):
        levels = [s["level"] for s in check(tables, case["text"])["sentences"]]
        said = "wrong" if "wrong" in levels else "ok" if set(levels) == {"ok"} else "person"
        kind = "correct sentences" if case["good"] else case["fault"]
        row = rows.setdefault(kind, {"kind": kind, "good": case["good"], "total": 0, "ok": 0, "wrong": 0, "person": 0})
        row["total"] += 1
        row[said] += 1
        if case.get("fresh") and not case["good"]:  # written after the rules were fixed, and not used to change them
            fresh["faulty"] += 1
            fresh["passed"] += said == "ok"
        if said == ("wrong" if case["good"] else "ok"):
            slips.append({"text": case["text"], "said": said, "kind": kind})
    return {"rows": list(rows.values()), "slips": slips, "fresh": fresh}


def nudged(c: Cell) -> Cell:
    if c.below:
        return replace(c, shown="0.2")
    step = Decimal(1).scaleb(c.value.as_tuple().exponent)
    return replace(c, shown=str(c.value + step))


def one_digit(tables: Tables, text: str, alpha: float) -> dict:
    """Moves each cited cell up by one in its last digit, one at a time, and asks whether the sentence that cites it is still passed."""
    cites: dict[str, list[tuple[str, str | None]]] = {}
    reader = Reader(tables, alpha)
    for s in sentences(text):
        subject = reader.last
        row = reader.sentence(s)
        if row["level"] == "ok":
            for f in row["findings"]:
                if f["cell"]:
                    cites.setdefault(f["cell"], []).append((s, subject))
    missed = []
    tested = list(cites)[:MAX_CELLS]
    for cid in tested:
        cell = next(c for c in tables.cells if c.id == cid)
        moved = Tables([nudged(c) if c is cell else c for c in tables.cells], tables.words, tables.arms, tables.names)
        caught = False
        for s, subject in cites[cid]:
            r = Reader(moved, alpha)
            r.last = subject
            caught = caught or r.sentence(s)["level"] != "ok"
        if not caught:
            missed.append({"text": cites[cid][0][0], "cell": f"Table {cell.table}, {cell.measure}, {cell.arm}: {cell.shown} to {nudged(cell).shown}"})
    return {"cells": len(tested), "caught": len(tested) - len(missed), "missed": missed}
