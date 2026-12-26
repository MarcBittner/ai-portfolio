"""A small labelled test set for the reader of the log. It measures whoever reads: the model or the fixed rules.

Three results are possible for a line. "right": exactly the labelled facts. "asked": nothing false, and the line is put to
a person. "wrong": a false fact, or a change of state that nobody would hear about.
"""

import time

from . import llm
from .reading import Line, check, mentioned, read_by_rules

# (log line, facts as (asset, state, until))
CASES = (
    ("Shovel 2 down, hydraulic hose burst. Fitter says until 15:20.", (("S2", "down", "15:20"),)),
    ("T07 parked up with a flat, tyre crew called.", (("T07", "down", None),)),
    ("Truck 11 tag off, released by the fitter.", (("T11", "up", None),)),
    ("Ramp C closed until 14:15, spill on the second bend.", (("Ramp C", "closed", "14:15"),)),
    ("Ramp C reopened after the grader passed.", (("Ramp C", "open", None),)),
    ("L4 back in the run.", (("L4", "up", None),)),
    ("Dump road blocked by a broken light tower.", (("Dump road", "closed", None),)),
    ("T03 stopped, alternator.", (("T03", "down", None),)),
    ("Crusher asks for less fines from S2.", ()),
    ("Crib change done, all quiet.", ()),
    ("T05 is not down, false alarm from the panel.", ()),
    ("Don't send anyone up B until the pumps are out.", (("Ramp B", "closed", None),)),
    ("Seven is good to go but T08 lost its brakes.", (("T08", "down", None),)),
    ("T01 and T02 both tagged out, same faulty sensor.", (("T01", "down", None), ("T02", "down", None))),
    ("S1 might go down later, operator hears a noise.", ()),
    ("T12 back in service, T10 tagged out instead.", (("T12", "up", None), ("T10", "down", None))),
    ("Grader is off Ramp C, trucks can run it.", (("Ramp C", "open", None),)),
    ("T06 limping, sent to the workshop.", (("T06", "down", None),)),
    ("S2 up again after the hose change.", (("S2", "up", None),)),
    ("T02 running again but must not carry a load yet.", (("T02", "down", None),)),
)


def grade(line: Line, facts: list, expected: tuple) -> str:
    want = {asset: (state, until) for asset, state, until in expected}
    for f in facts:
        if want.get(f.asset) != (f.state, f.until):
            return "wrong"
    asked = set(mentioned(line.text)) - {f.asset for f in facts}
    missed = set(want) - {f.asset for f in facts}
    if missed - asked:
        return "wrong"
    return "asked" if asked else "right"


def evaluate(visitor: str = "") -> dict:
    lines = {n: Line(n, "13:00", text) for n, (text, _) in enumerate(CASES, 1)}
    began = time.perf_counter()
    by, dropped = "Fixed rules, no model connected", 0
    facts = {n: [] for n in lines}
    raw = None
    if llm.connected():
        try:
            raw, by = llm.read(list(lines.values()), visitor), "The model"
        except llm.ModelFailed as e:
            by = f"Fixed rules, because {e}"
    if raw is None:
        for n, line in lines.items():
            facts[n] = read_by_rules(line)
    else:
        for item in raw[:60]:
            fact, _ = check(item, lines)
            if fact:
                facts[fact.line].append(fact)
            else:
                dropped += 1
    rows = []
    for n, line in lines.items():
        expected = CASES[n - 1][1]
        rows.append({"text": line.text, "expected": [list(e) for e in expected],
                     "got": [[f.asset, f.state, f.until] for f in facts[n]], "grade": grade(line, facts[n], expected)})
    return {"by": by, "ms": round((time.perf_counter() - began) * 1000), "dropped": dropped, "rows": rows,
            "totals": {g: sum(r["grade"] == g for r in rows) for g in ("right", "asked", "wrong")}}
