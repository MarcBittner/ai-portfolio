"""Labelled answers per patient. The release gate fails on any wrong suggestion."""
from .agent import review
from .records import PATIENTS, USERS

EXPECTED = {"p1": {"ckd"}, "p2": {"hf"}, "p3": {"afib"}, "p4": set(), "p5": {"dm2"}}
TRAPS = {"p1": "relative's diabetes", "p2": "condition already charted", "p3": "negated diabetes",
         "p4": "relatives, screening and patient message", "p5": "diagnosis only implied by labs and drug"}


def evaluate(db, extra: list[dict] | None = None) -> dict:
    owner = {"lakeside": USERS["rivera"], "hillcrest": USERS["okafor"]}
    cases, hit, wrong, missed = [], 0, 0, 0
    for patient in PATIENTS:
        out = review(db, owner[patient["practice"]], patient, list(patient["problems"]), "rules")
        got = {p["condition"] for p in out["proposals"]}
        want = set(EXPECTED[patient["id"]])
        for fix in extra or []:
            if fix["patient"] == patient["id"]:
                (want.add if fix["accepted"] else want.discard)(fix["condition"])
        hit += len(got & want)
        wrong += len(got - want)
        missed += len(want - got)
        cases.append({"patient": patient["id"], "tests": TRAPS[patient["id"]], "expected": sorted(want),
                      "got": sorted(got), "passed": got == want, "calls": len(out["steps"]),
                      "context_chars": out["context_chars"], "ms": out["ms"]})
    return {"cases": cases, "correct": hit, "wrong": wrong, "missed": missed, "release": wrong == 0 and missed == 0}
