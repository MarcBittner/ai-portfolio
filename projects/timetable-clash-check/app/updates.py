"""Today's seating program against an update, on five saved schools."""

import inspect
from functools import lru_cache

from . import checker
from .desk import load
from .seat import seat
from .versions import repaired, today, tonight

SEEDS = (3, 4, 5, 6, 7)


def result(school, seats):
    by_id = {c["id"]: c["course"] for c in school["classes"]}
    missing = {s["id"]: [c for c in s["wants"] if c not in {by_id[i] for i in seats[s["id"]]}] for s in school["students"]}
    return {"seats": seats, "missing": {s: m for s, m in missing.items() if m}, "lost": []}


def line_of(module):
    return next(line.strip() for line in inspect.getsource(module.free).splitlines() if line.strip().startswith("return"))


@lru_cache(maxsize=1)
def yesterdays():
    return tuple((school, result(school, seat(school, today))) for school in map(load, SEEDS))


@lru_cache(maxsize=2)
def run(name):
    version = {"tonight": tonight, "repaired": repaired}[name]
    schools, harmed, faults_by_rule = [], [], {r: 0 for r in checker.RULES}
    for number, (school, old) in enumerate(yesterdays(), 1):
        new = result(school, seat(school, version, previous=old["seats"]))
        faults = checker.check(school, new, old)
        for rule, _ in faults:
            faults_by_rule[rule] += 1
        people = {s["id"]: s for s in school["students"]}
        classes = {c["id"]: c for c in school["classes"]}
        for rule, who in faults:
            if rule == "two_places":
                at = {}
                for i in new["seats"][who]:
                    at.setdefault(classes[i]["period"], []).append(classes[i]["course"])
                period, both = next((p, c) for p, c in sorted(at.items()) if len(c) > 1)
                harmed.append({"school": number, "text": f"School {number}: {people[who]['name']} (grade {people[who]['grade']}) would sit in {' and '.join(both)}, both in period {period}."})

        def full(r, people=school["students"]):
            return sum(len(r["seats"][s["id"]]) == len(s["wants"]) for s in people)

        schools.append({"school": number, "today": full(old), "update": full(new), "faults": len(faults)})
    before = sum(s["today"] for s in schools)
    after = sum(s["update"] for s in schools)
    gain, n = after - before, len(harmed)
    hit = len({h["school"] for h in harmed})
    passed = not any(faults_by_rule.values())
    if passed:
        sentence = (f"Passed. The repaired update gives {gain} more students everything they asked for, at the five schools together. "
                    "The checker finds no broken rule.")
    else:
        sentence = (f"Stopped. The update gives {gain} more students everything they asked for, but {n} students would sit in two classes at once, "
                    f"at {hit} of {len(SEEDS)} schools.")
    return {
        "passed": passed,
        "sentence": sentence,
        "schools": schools,
        "students": sum(len(load(s)["students"]) for s in SEEDS),
        "rules": [{"text": t, "broken": faults_by_rule[r]} for r, t in checker.RULES.items()],
        "harmed": [h["text"] for h in harmed[:10]],
        "more": max(0, n - 10),
        "today_line": line_of(today),
        "update_line": line_of(version),
    }
