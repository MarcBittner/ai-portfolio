"""The check and the average rule on 40 made-up pairs of versions whose truth is known."""
import json
from functools import cache

from . import logs, rule

RIGHT = {"real fall": "stop", "improvement that hides a fall": "stop", "chance": "release",
         "too few cases": "cannot tell", "bad grader": "grader not trusted"}
FALLS = ("real fall", "improvement that hides a fall")


def decide(pair):
    cases = [rule.Case(str(i), c["kind"], c["old"], c["new"]) for i, c in enumerate(pair["cases"], 1)]
    marks = pair.get("calibration")
    calibration = rule.calibrate(marks["person"], marks["grader"]) if marks else None
    verdict = rule.judge(cases, calibration=calibration, **pair["rule"])
    return {"pair": pair["pair"], "truth": pair["truth"], "cases": len(cases), "check": verdict.decision,
            "average_rule": rule.average_rule(cases)}


def _tally(rows, who):
    return {
        "right": sum(r[who] == RIGHT[r["truth"]] for r in rows),
        "right_of_release_or_stop": sum(r[who] == RIGHT[r["truth"]] for r in rows
                                        if RIGHT[r["truth"]] in ("release", "stop")),
        "falls_slipped": sum(r[who] == "release" for r in rows if r["truth"] in FALLS),
        "good_held": sum(r[who] != "release" for r in rows if r["truth"] == "chance"),
    }


@cache
def count():
    rows = [decide(p) for p in json.loads((logs.DATA / "pairs.json").read_text())]
    return {
        "pairs": len(rows), "release_or_stop": sum(RIGHT[r["truth"]] in ("release", "stop") for r in rows),
        "falls": sum(r["truth"] in FALLS for r in rows), "good": sum(r["truth"] == "chance" for r in rows),
        "check": _tally(rows, "check"), "average_rule": _tally(rows, "average_rule"), "rows": rows,
    }
