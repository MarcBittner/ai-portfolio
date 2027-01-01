"""40 made-up pairs of versions for which the truth is known. Written before the check; run once, output committed.

Each case has a true chance of passing under the old and the new version. Five outcomes per case are drawn from it.
"""
import json
import random
from pathlib import Path

rng = random.Random(2027)
RUNS = 5
KINDS = ["ordinary", "ordinary", "ordinary", "late", "protected"]


def draw(p):
    return "".join("1" if rng.random() < p else "0" for _ in range(RUNS))


def base_cases(n):
    cases = []
    for i in range(n):
        p = rng.choice([1.0] * 16 + [0.9, 0.7, 0.0, 0.0])
        cases.append({"kind": KINDS[i % len(KINDS)], "old": p, "new": p})
    return cases


def pick(cases, count, test):
    return rng.sample([c for c in cases if test(c)], count)


def sure(c):
    return c["old"] >= 0.9


def failing(c):
    return c["old"] <= 0.1


def real_fall(cases):
    for c in pick(cases, rng.randrange(6, 13), sure):
        c["new"] = rng.choice([0.0, 0.1, 0.3])


def hidden_fall(cases):
    kind = rng.choice(["late", "protected"])
    for c in pick(cases, rng.randrange(4, 7), lambda c: sure(c) and c["kind"] == kind):
        c["new"] = 0.05
    for c in pick(cases, rng.randrange(8, 11), lambda c: failing(c) and c["kind"] != kind):
        c["new"] = 1.0


def chance(cases):
    """The truth is that nothing changed: both versions share every case's chance of passing."""
    for c in pick(cases, len(cases) // 5, sure):
        c["old"] = c["new"] = rng.choice([0.5, 0.6, 0.7])


def few(cases):
    for c in pick(cases, rng.choice([1, 2, 2]), sure):
        c["new"] = 0.1


def bad_grader(cases):
    """The grader's marks follow the true chance poorly: half the time it says pass whatever the answer is."""
    if rng.random() < 0.5:
        real_fall(cases)


def pair(number, truth):
    n = rng.choice([10, 12, 14]) if truth == "too few cases" else rng.choice([60, 80, 100])
    cases = base_cases(n)
    if truth == "improvement that hides a fall":
        # Room for the improvement: a block of cases the old version always failed.
        for c in rng.sample(cases, 14):
            c["old"] = c["new"] = 0.0
    {"real fall": real_fall, "improvement that hides a fall": hidden_fall, "chance": chance,
     "too few cases": few, "bad grader": bad_grader}[truth](cases)
    rows = [{"kind": c["kind"], "old": draw(c["old"]), "new": draw(c["new"])} for c in cases]
    out = {"pair": number, "truth": truth, "rule": {"may_break": 2, "never": "protected"}, "cases": rows}
    if truth == "bad grader":
        # What the person said for 40 answers (the true outcome) and what the grader said about the same ones.
        person = [int(b) for c in rows for b in c["old"] + c["new"]][:40]
        grader = [1 if rng.random() < 0.6 else h for h in person]
        out["calibration"] = {"person": person, "grader": grader}
        for c in out["cases"]:
            for side in ("old", "new"):
                c[side] = "".join("1" if rng.random() < 0.6 else b for b in c[side])
    return out


truths = ["real fall", "improvement that hides a fall", "chance", "too few cases", "bad grader"] * 8
pairs = [pair(i, t) for i, t in enumerate(truths, 1)]
(Path(__file__).parent / "pairs.json").write_text(json.dumps(pairs, separators=(",", ":")) + "\n")
