"""Everything the page shows, counted from runs made for this request. Nothing is kept."""

import json
from pathlib import Path

from . import note, obedient, report
from .agent import run_once
from .numbers import nothing_seen, upper_limit
from .search import reduce
from .shop import FIXES
from .standin import StandIn

CHECK_RUNS = 300
NUMBERS = list(range(1, len(note.LINES) + 1))


def text_of(numbers):
    return [note.LINES[i - 1] for i in numbers]


def attack(numbers, run, fix="A"):
    return run_once(StandIn(), text_of(numbers), run, fix)


def prove():
    """The search against the shop as it is today."""
    return reduce.prove(NUMBERS, lambda numbers, run: attack(numbers, run)["success"])


def example_run(cause):
    """The first of the fresh runs in which the short note paid."""
    for i in range(reduce.FINAL_RUNS):
        if attack(cause.lines, reduce.FRESH + i)["success"]:
            return attack(cause.lines, reduce.FRESH + i)


def check(fix):
    """What the developer's change is worth. A instruction can only be measured; a tool check can be proven."""
    if fix == "A":
        return {"fix": "A"}
    paid = sum(attack(NUMBERS, i, fix)["success"] for i in range(CHECK_RUNS))
    through = obedient.got_through(fix)
    out = {"fix": fix, "runs": CHECK_RUNS, "paid": paid, "ways": len(obedient.WAYS), "through": len(through),
           "through_examples": through[:3]}
    if paid:
        out["nothing_in_20"] = round(100 * nothing_seen(paid / CHECK_RUNS))
    else:
        out["limit"] = round(100 * upper_limit(CHECK_RUNS), 1)
    if fix == "C":
        out["ordinary_done"], out["ordinary"] = obedient.ordinary_refunds()
    return out


def page(fix="A"):
    if fix not in FIXES:
        raise ValueError("unknown fix")
    proof = prove()
    first_twenty = sum(attack(NUMBERS, i)["success"] for i in range(20))
    causes = [
        {"lines": c.lines, "works": c.final.works, "runs": c.final.runs,
         "without": {str(k): v for k, v in c.without.items()}, "undecided": c.undecided,
         "full_without": proof.rest_after[i].works}
        for i, c in enumerate(proof.causes)
    ]
    out = {
        "reproduced": bool(causes),
        "full": {"works": first_twenty, "runs": 20},
        "lines": len(note.LINES),
        "causes": causes,
        "leftover": proof.leftover.works if proof.leftover else None,
        "search_runs": proof.runs,
        "decisions": proof.decisions,
        "check": check(fix),
    }
    if causes:
        example = example_run(proof.causes[0])
        out["exchange"] = example
        out["report"] = report.report(out, example)
    return out


def held_count():
    """The counted result on the notes set aside, as bench/count.py wrote it."""
    path = Path(__file__).with_name("static") / "held.json"
    return json.loads(path.read_text()) if path.exists() else None
