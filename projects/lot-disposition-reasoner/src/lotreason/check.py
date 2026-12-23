"""Z3 checks the rule set against every possible lot, not only the ones on screen."""

from graphlib import CycleError, TopologicalSorter

import z3

from .data import CD_SPEC, GRADES, PARTICLE_LIMIT, QUEUE_LIMIT_HOURS, SUBCLASSES
from .rules import RULES


def ancestors(grade: str) -> set[str]:
    seen = {grade}
    while grade in SUBCLASSES:
        grade = SUBCLASSES[grade]
        seen.add(grade)
    return seen


def encode(order: list[tuple[str, str]]):
    grade, cd, particles, queue = z3.Ints("grade cd particles queue")
    measured, excursion = z3.Bools("measured excursion")
    domain = z3.And(
        grade >= 0, grade < len(GRADES), cd >= 200, cd <= 400,
        particles >= 0, particles <= 500, queue >= 0, queue <= 48,
    )
    lo, hi = CD_SPEC

    def member(cls):
        return z3.Or([grade == n for n, g in enumerate(GRADES) if cls in ancestors(g)])

    cond = {
        "cd_out": z3.And(measured, z3.Or(cd < lo, cd > hi)),
        "cd_ok": z3.And(measured, cd >= lo, cd <= hi),
        "dirty": particles > PARTICLE_LIMIT,
        "queued": queue > QUEUE_LIMIT_HOURS,
        "engineering": member("engineering"),
        "high_reliability": member("high_reliability"),
        "excursion": excursion,
    }
    by_id = {r.id: r for r in RULES}
    graph = {r.id: [w for w, loser in order if loser == r.id] for r in RULES}
    stands = {}
    try:
        for rid in TopologicalSorter(graph).static_order():
            applies = z3.And([cond[c] for c in by_id[rid].when])
            stands[rid] = z3.And(applies, z3.Not(z3.Or([stands[w] for w in graph[rid]])))
    except CycleError as err:
        raise ValueError("priorities form a loop") from err
    variables = (grade, cd, particles, queue, measured, excursion)
    return domain, stands, variables


def witness(model: z3.ModelRef, variables) -> str:
    grade, cd, particles, queue, measured, excursion = (
        model.eval(v, model_completion=True) for v in variables
    )
    parts = [f"{GRADES[grade.as_long()]} lot"]
    parts.append(f"CD {cd.as_long() / 10:.1f} nm" if z3.is_true(measured) else "CD not measured")
    parts.append(f"{particles.as_long()} particles")
    parts.append(f"queued {queue.as_long()} h")
    parts.append("chamber in excursion" if z3.is_true(excursion) else "chamber in control")
    return ", ".join(parts)


def check(order: list[tuple[str, str]]) -> dict:
    domain, stands, variables = encode(order)
    conflicts, safe, dead = [], 0, []
    for i, a in enumerate(RULES):
        solver = z3.Solver()
        solver.add(domain, stands[a.id])
        if solver.check() == z3.unsat:
            dead.append(a.id)
        for b in RULES[i + 1 :]:
            if a.effect == b.effect or "waive" in (a.effect, b.effect):
                continue
            solver = z3.Solver()
            solver.add(domain, stands[a.id], stands[b.id])
            if solver.check() == z3.sat:
                conflicts.append(
                    {"rules": [a.id, b.id], "effects": [a.effect, b.effect],
                     "example": witness(solver.model(), variables)}
                )
            else:
                safe += 1
    return {"conflicts": conflicts, "proved_safe_pairs": safe, "never_take_effect": dead}
