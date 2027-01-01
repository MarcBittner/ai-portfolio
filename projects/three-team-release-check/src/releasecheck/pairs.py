"""The count: the check and a plain first rule, both judged on 40 made-up pairs with known truth."""
import json

from .paths import DATA
from .rule import RUNS, Case, Rule, agreement, judge

RIGHT = {"real fall": "stop", "improvement that hides a fall": "stop", "chance": "release",
         "too few cases": "cannot tell", "bad grader": "grader not used"}
FALLS = ("real fall", "improvement that hides a fall")


def _cases(pair: dict) -> list[Case]:
    return [Case(str(i), c["kind"], c["old"].count("1"), c["new"].count("1")) for i, c in enumerate(pair["cases"])]


def check(pair: dict) -> str:
    marks = pair.get("calibration")
    if marks and not agreement(marks["person"], marks["grader"]).used:
        return "grader not used"
    return judge(_cases(pair), Rule(**pair["rule"])).decision


def average_rule(pair: dict) -> str:
    """The first rule teams reach for: the average may not fall by more than 2 points."""
    cases = _cases(pair)
    runs = RUNS * len(cases)
    fall = 100 * (sum(c.old for c in cases) - sum(c.new for c in cases)) / runs
    return "stop" if fall > 2 else "release"


def count(decide, pairs: list[dict]) -> dict:
    said = [(p["truth"], decide(p)) for p in pairs]
    return {
        "right": sum(verdict == RIGHT[truth] for truth, verdict in said),
        "slipped": sum(verdict == "release" for truth, verdict in said if truth in FALLS),
        "falls": sum(truth in FALLS for truth, _ in said),
        "held": sum(verdict != "release" for truth, verdict in said if truth == "chance"),
        "good": sum(truth == "chance" for truth, _ in said),
        "by_truth": {t: sum(v == RIGHT[t] for truth, v in said if truth == t) for t in RIGHT},
    }


def the_count() -> dict:
    pairs = json.loads((DATA / "pairs.json").read_text())
    return {"pairs": len(pairs), "check": count(check, pairs), "average": count(average_rule, pairs)}
