"""Which part of the pull request did it, and what can still ship.

A suspect is only a guess, from the rule below or from a language model. The answer comes from
undoing the suspect and running the gate again.
"""

from .farm import Change
from .rules import Verdict


def rule_suspect(verdict: Verdict, active):
    """The part of the change that usually causes this kind of block."""
    if verdict.reason in ("broken", "range"):
        order = ("decode", "attention", "cache")
    else:
        order = ("cache", "attention", "decode")
    return next(c for c in order if c in active)


def find_cause(change: Change, verdict: Verdict, evaluate, suspect=None):
    """Undo one part at a time until the pair passes, then put back what was not to blame.

    evaluate(change) runs the gate. Returns the parts that must stay off and each run made.
    """
    dropped, trials = [], []
    while verdict.state != "pass" and (active := change.without(dropped).active()):
        guess = suspect if suspect in active else rule_suspect(verdict, active)
        suspect = None  # a guess is used once; after that the new evidence decides
        dropped.append(guess)
        verdict = evaluate(change.without(dropped))
        trials.append({"without": tuple(dropped), "verdict": verdict})
    for part in list(dropped):
        if len(dropped) == 1:
            break
        fewer = [d for d in dropped if d != part]
        if not any(set(t["without"]) == set(fewer) for t in trials):
            trials.append({"without": tuple(fewer), "verdict": evaluate(change.without(fewer))})
        if next(t for t in trials if set(t["without"]) == set(fewer))["verdict"].state == "pass":
            dropped = fewer
    return tuple(dropped), trials


def plans(cells, change, drops, saved_per_day, upkeep):
    """The two ways to ship, best first: keep the old code on some pairs, or cut it for all."""
    held = {cell: tuple(drop) for cell, drop in drops.items() if drop}
    cut = tuple(sorted({part for drop in held.values() for part in drop}))
    exceptions = {
        "id": "exceptions",
        "holds": held,
        "saved": sum(saved_per_day(c, change.without(held.get(c, ()))) for c in cells),
        "upkeep": upkeep * len(held),
    }
    everywhere = {
        "id": "everywhere",
        "holds": {c: cut for c in cells},
        "saved": sum(saved_per_day(c, change.without(cut)) for c in cells),
        "upkeep": 0,
    }
    both = [exceptions, everywhere]
    for plan in both:
        plan["net"] = plan["saved"] - plan["upkeep"]
    return sorted(both, key=lambda p: -p["net"]), cut
