"""Counts, for one set and each setting, the firms with the right step, a wrong one, or left to a person.

This is the only code that reads the files with the right steps. The app gets the finished counts.
"""

from __future__ import annotations

import json
import sys

from make_data import HERE, PLAN, ROOT, build_set
from nextstep import SETTINGS
from nextstep.engine import Book

OUTCOMES = ("right", "wrong", "left")


def book_of(which: str) -> Book:
    data, _ = build_set(which)
    data["readings"] = json.loads((HERE / "readings" / which / "call_readings.json").read_text())
    return Book(data)


def outcome(decision, truth: dict) -> str:
    if (decision.step, decision.person, decision.until) == (truth["step"], truth["person"], truth["until"]):
        return "right"
    return "left" if decision.step == "ask" else "wrong"


def score(which: str) -> dict:
    answers = json.loads((ROOT / "answers" / f"set_{which}.json").read_text())
    book = book_of(which)
    firms = [a["firm"] for a in answers]
    result = {"firms": len(answers), "planted": sum(1 for a in answers if a["planted"]), "settings": {},
              "kinds": [{"kind": kind, "firms": count} for kind, _, _, count in PLAN]}
    for setting in SETTINGS:
        decisions = book.decide_all(setting, firms)
        marks = [(a["kind"], outcome(decisions[a["firm"]], a)) for a in answers]
        result["settings"][setting] = {o: sum(1 for _, m in marks if m == o) for o in OUTCOMES}
        for row in result["kinds"]:
            row[setting] = {o: sum(1 for k, m in marks if k == row["kind"] and m == o) for o in OUTCOMES}
    return result


if __name__ == "__main__":
    which = sys.argv[1] if len(sys.argv) > 1 else "b"
    result = score(which)
    print(json.dumps(result["settings"]))
    for row in result["kinds"]:
        print(f"{row['kind']:38}", *(f"{row[s]['right']}/{row[s]['wrong']}/{row[s]['left']}" for s in SETTINGS))
    if which == "b":
        (ROOT / "src/nextstep/data/counts.json").write_text(json.dumps(result, indent=1) + "\n")
