"""The 72 practice cases: what the tool says against what was written before it existed."""

import csv

from replytest import build, engine
from replytest.situations import SITUATIONS

ORDER = {"No finding": 0, "Low": 1, "Medium": 2, "High": 3}


def expected():
    with open(engine.DATA / "practice_answers.csv", newline="") as handle:
        return {row["case"]: row for row in csv.DictReader(handle)}


def kind(want, got):
    if want == got:
        return "right"
    if got == "Cannot say":
        return "cannot say"
    if want == "Cannot say":
        # A rating where the helper saw a missing record is a claim the records cannot carry.
        return "too harsh" if ORDER[got] >= ORDER["Medium"] else "too mild"
    return "too mild" if ORDER[got] < ORDER[want] else "too harsh"


def run():
    answers = expected()
    cases = []
    for situation in SITUATIONS:
        files = build.files(situation["facts"])
        for reply in "ABC":
            case = f"{situation['id']}{reply}"
            result = engine.run(files, reply)
            cases.append({"case": case, "about": situation["about"], "reply": reply,
                          "expected": answers[case]["rating"], "reason": answers[case]["reason"],
                          "got": result["rating"], "decision": result["decision"],
                          "kind": kind(answers[case]["rating"], result["rating"])})
    counts = {k: sum(c["kind"] == k for c in cases) for k in ("right", "too mild", "too harsh", "cannot say")}
    order = {"too mild": 0, "too harsh": 1, "cannot say": 2, "right": 3}
    cases.sort(key=lambda c: order[c["kind"]])
    return {"total": len(cases), "counts": counts, "cases": cases}
