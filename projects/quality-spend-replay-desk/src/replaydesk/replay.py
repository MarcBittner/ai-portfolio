"""Runs past changes again as if some investments had already been in place."""
from dataclasses import dataclass

from .records import Change

OPTIONS = {
    "ai_review": {"name": "AI reviews low-risk changes", "weeks": 3,
                  "does": "Low-risk changes wait half an hour for an AI review instead of a person. What people found there is no longer found."},
    "flaky_tests": {"name": "Repair flaky tests", "weeks": 5, "does": "The pipeline runs once. No reruns."},
    "affected_tests": {"name": "Run only the affected tests", "weeks": 6, "does": "The pipeline takes the share of tests that the change touches."},
    "contract_tests": {"name": "Contract tests between services", "weeks": 6, "does": "Catch defects where two services disagree."},
    "money_tests": {"name": "Replay real invoices as tests", "weeks": 7, "does": "Catch wrong amounts, tax and currency."},
    "auto_checks": {"name": "Automate the manual test round", "weeks": 7,
                    "does": "Half an hour instead of the manual round. Catches broken screens, but not the rest of what testers found."},
    "release_on_demand": {"name": "Release on demand", "weeks": 4, "does": "A finished change waits half an hour at most, not for the release day."},
}
QUICK = 0.5
CATCHES = {"contract_tests": {"contract"}, "money_tests": {"money"}, "auto_checks": {"screen"}}


@dataclass(frozen=True)
class Rules:
    catch: float = 0.7


@dataclass
class Outcome:
    changes: int = 0
    hours: float = 0
    major: float = 0
    minor: float = 0
    review: float = 0
    pipeline: float = 0
    manual: float = 0
    wait: float = 0
    review_longer: int = 0
    lost: float = 0


def replay_one(c: Change, bought: set, rules: Rules) -> dict:
    light = "ai_review" in bought and c.risk == "low"
    review = min(c.review, QUICK) if light else c.review
    pipeline = c.ci * (c.affected if "affected_tests" in bought else 1) * (1 if "flaky_tests" in bought else 1 + c.reruns)
    manual = min(c.manual, QUICK) if "auto_checks" in bought else c.manual
    wait = min(c.wait, QUICK) if "release_on_demand" in bought else c.wait
    escapes = 0.0
    if c.defect != "none":
        still_found = (c.found_by == "review" and not light) or (c.found_by == "manual" and "auto_checks" not in bought)
        if not still_found:
            # Several new tests for one cause still count as one chance to catch it.
            escapes = 1 - rules.catch if any(c.cause in CATCHES[o] for o in bought if o in CATCHES) else 1.0
    return {"review": review, "pipeline": pipeline, "manual": manual, "wait": wait,
            "hours": max(review, pipeline) + manual + wait, "escapes": escapes}


def replay(changes: list[Change], bought: set, rules: Rules) -> Outcome:
    out = Outcome(changes=len(changes))
    for c in changes:
        r = replay_one(c, bought, rules)
        for k in ("hours", "review", "pipeline", "manual", "wait"):
            setattr(out, k, getattr(out, k) + r[k])
        out.review_longer += r["review"] >= r["pipeline"]
        if c.defect == "major":
            out.major += r["escapes"]
        elif c.defect == "minor":
            out.minor += r["escapes"]
        if c.found_by in ("review", "manual"):
            out.lost += r["escapes"]
    return out
