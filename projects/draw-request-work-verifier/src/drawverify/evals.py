"""Offline eval: reading accuracy per wording class, and seeded defects per check. Exits 1 below the gate."""

import json
import sys

from . import extract, verify
from .data import LOAN, SCENARIOS

READING = [
    ("percent", "Framing: 85% complete, third floor sheathing remaining.", 85),
    ("percent", "Roofing: 50% complete.", 50),
    ("percent", "Drywall: 0% - not started.", 0),
    ("fraction", "Framing finished on 3 of 4 buildings.", 75),
    ("fraction", "Drywall hung on 1 of 3 floors.", 33),
    ("complete", "Foundations complete, slab cured.", 100),
    ("complete", "Site work is complete and paving is done.", 100),
    ("not started", "Drywall not started.", 0),
    ("vague", "The roof is about half done on the north side and the south side is still bare.", None),
    ("vague", "Plumbing and electrical rough-in is mostly done, inspectors passed it.", None),
    ("vague", "Drywall crews have just started hanging board in building A.", None),
    ("vague", "Framing is nearly complete.", None),
]

GATE_READING = 1.0
GATE_DEFECTS = 1.0

DEFECTS = [
    ("OVERCLAIM", "overclaim", "FRM"),
    ("NO_EVIDENCE", "overclaim", "ROOF"),
    ("REGRESSION", "overclaim", "MEP"),
    ("STALE_INSPECTION", "overclaim", "report"),
    ("LIEN_WAIVER", "overclaim", "request"),
]


def run_scenario(sid: str, disabled=frozenset()):
    s = SCENARIOS[sid]
    ex = extract.extract(s["report"], LOAN["lines"], use_model=False)
    return verify.verify(LOAN, s["claimed"], ex, s["request_date"], extract.inspection_date(s["report"]),
                         s["lien_waiver_signed"], disabled)


def run(disabled=frozenset()) -> dict:
    classes: dict[str, list[bool]] = {}
    for cls, sentence, expected in READING:
        hit = extract.rule_percent(sentence)
        classes.setdefault(cls, []).append((hit[0] if hit else None) == expected)
    reading = {c: {"n": len(v), "correct": sum(v), "accuracy": sum(v) / len(v)} for c, v in classes.items()}
    reading_ok = all(r["accuracy"] >= GATE_READING for r in reading.values())

    defects = []
    for check, sid, where in DEFECTS:
        found = any(f["check"] == check and f["where"] == where for f in run_scenario(sid, disabled)["findings"])
        defects.append({"check": check, "scenario": sid, "where": where, "detected": found})
    clean = run_scenario("clean", disabled)
    false_alarms = len(clean["findings"])
    detection = sum(d["detected"] for d in defects) / len(defects)
    passed = reading_ok and detection >= GATE_DEFECTS and false_alarms == 0
    return {"reading": reading, "defects": defects, "detection": detection, "false_alarms": false_alarms,
            "disabled": sorted(disabled), "gate": {"reading": GATE_READING, "defects": GATE_DEFECTS, "false_alarms": 0},
            "passed": passed}


def main(argv: list[str]) -> int:
    disabled = frozenset(a.split("=", 1)[1].upper() for a in argv if a.startswith("--disable="))
    out = run(disabled)
    print(json.dumps(out, indent=2))
    return 0 if out["passed"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
