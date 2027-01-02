"""The count: the run against right answers written by hand before the reading and matching code.

Rules and word lists were fixed on solicitations 1 to 4. The figures come from 5 to 8.
"""
import json
from functools import lru_cache

from . import engine, months
from .corpus import DATA, corpus

HELD_OUT = ("s5", "s6", "s7", "s8")


def truth() -> dict:
    return json.loads((DATA / "truth.json").read_text())


def whole_profile(req: dict, due_month: str, sol: str) -> set[str]:
    """The same facts and conditions, but any job of a person may meet any of them."""
    c = corpus()
    people = engine.evaluate(req, due_month)
    named = set()
    for person, entries in people.items():
        jobs = [j for j in c.jobs.values() if j["person"] == person]
        facts = [f for j in jobs for f in c.facts.get(j["id"], [])]
        sectors = {n.split(":", 1)[1] for j in jobs for n in engine.graph().above(j["id"]) if n.startswith("sector:")}
        ok = (
            any(f["part"] in req["parts"] for f in facts)
            and (req["outcome"] != "granted" or any(f["outcome"] == "granted" for f in facts))
            and (not req["impact"] or any(f["impact"] in req["impact"] for f in facts))
            and (not req["sector"] or req["sector"] in sectors)
            and (not req["within_years"] or max(months.index(j["end"]) for j in jobs)
                 >= engine.limit_month(due_month, req["within_years"]))
            and (not req["min_users"] or any((f["users"] or 0) >= req["min_users"] for f in facts))
            and (not req["min_years"] or months.union_months(
                months.months_of(e["job"]["start"], e["job"]["end"]) for e in entries) >= 12 * req["min_years"])
        )
        if ok and not engine.held_reason(person, sol, due_month):
            named.add(person)
    return named


@lru_cache(maxsize=1)
def count() -> dict:
    c, answers = corpus(), truth()
    faults = {"named_wrong": [], "missed": [], "nobody_but_somebody": [], "somebody_but_nobody": []}
    profile_wrong, right_jobs, among = [], 0, {"keywords": 0, "meaning": 0, "both": 0}
    requirements = 0
    for sol in HELD_OUT:
        due = c.header(sol)["due_month"]
        read = {r["number"]: r for r in c.requirements(sol)}
        for key, answer in sorted(answers[sol].items()):
            number, want = int(key), set(answer["people"])
            requirements += 1
            req = read.get(number)
            got = {p["id"] for p in engine.decide(req, sol)["all_experts"]} if req else set()
            where = f"{c.header(sol)['number']}, requirement {number}"
            for person in sorted(got - want):
                faults["named_wrong"].append(f"{where}: {c.names[person]}")
            for person in sorted(want - got):
                faults["missed"].append(f"{where}: {c.names[person]}")
            if want and not got:
                faults["nobody_but_somebody"].append(where)
            if got and not want:
                faults["somebody_but_nobody"].append(where)
            if not req:
                continue
            never = whole_profile(req, due, sol) - want - set(answer.get("held", []))
            if never:
                profile_wrong.append(f"{where}: {', '.join(sorted(c.names[p] for p in never))}")
            order = engine.ranking(engine.query_of(req))
            wanted_jobs = {j for jobs in answer["people"].values() for j in jobs}
            right_jobs += len(wanted_jobs)
            for name in among:
                among[name] += len(wanted_jobs & set(order[name][:30]))
    return {"requirements": requirements, "solicitations": len(HELD_OUT), "faults": faults,
            "whole_profile": profile_wrong, "right_jobs": right_jobs, "first_30": among}
