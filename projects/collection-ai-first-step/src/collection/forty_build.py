"""Judge the method on 40 made-up brands whose true values it never sees. Run once; a test runs it again.

python -m collection.forty_build
"""

import json
from pathlib import Path

from . import estimate, generate, verdict
from .model import AI_STEPS

# The brands on the page. Seeds 1001 to 1100 were the ones looked at while building.
FIRST_SEED = 5000
PLAYS = 100
QUOTA = {"most_hours_is_best": 10, "another_is_best": 12, "drawings_overload": 8, "factory_pace": 5, "too_close": 5}
OUT = Path(__file__).parent / "data" / "forty.json"


def truth(seed):
    p = generate.brand(seed)
    base = verdict.play(p, PLAYS)["ready"]
    ready = {s: verdict.play(verdict.with_ai(p, s), PLAYS)["ready"] for s in AI_STEPS}
    answer = verdict.decide(base, ready)
    if answer["kind"] == "none":
        answer["reason"] = verdict.why_none(p, base, PLAYS)
    biggest = max(AI_STEPS, key=lambda s: sum(p.work[s].values()))
    return p, {"base": round(base, 2), "ready": {s: round(v, 2) for s, v in ready.items()},
               "answer": answer, "biggest": biggest}


def kind_of(t):
    answer = t["answer"]
    if t["ready"]["concept"] < t["base"] - 1:
        return "drawings_overload"
    if answer["kind"] == "none":
        return "factory_pace" if answer["reason"] == "factory" else None
    if answer["kind"] == "close":
        return "too_close"
    return "most_hours_is_best" if answer["step"] == t["biggest"] else "another_is_best"


def picks(answer):
    if answer["kind"] == "none":
        return []
    return [answer["step"]] if answer["kind"] == "step" else answer["steps"]


def right(chosen, answer):
    """The same test for the method and for the rule."""
    if answer["kind"] == "none":
        return not chosen
    return bool(chosen) and set(chosen) <= set(picks(answer))


def fewer(chosen, t):
    return bool(chosen) and t["ready"][chosen[0]] < t["base"] - 1


def judge(seed):
    p, t = truth(seed)
    rows = [{k: str(v) for k, v in row.items()} for row in generate.record(p, seed)]
    out = verdict.run(estimate.params_from_record(rows, deadline=p.deadline), PLAYS)
    answer = {k: v for k, v in out["answer"].items() if k != "lowest_share"}
    rule = [out["rule"]]
    return {
        "seed": seed, "type": kind_of(t), "truth": t, "ours": answer, "rule": out["rule"],
        "ours_right": right(picks(answer), t["answer"]), "rule_right": right(rule, t["answer"]),
        "ours_fewer": fewer(picks(answer), t), "rule_fewer": fewer(rule, t),
        "ours_base": round(out["before"]["ready"], 2),
        "ours_ready": {s: round(c["ready"], 2) for s, c in out["choices"].items()},
    }


def main():
    wanted = dict(QUOTA)
    brands = []
    seed = FIRST_SEED
    while any(wanted.values()):
        kind = kind_of(truth(seed)[1])
        if kind and wanted[kind]:
            wanted[kind] -= 1
            brands.append(judge(seed))
            print(seed, kind, sum(wanted.values()), "to go", flush=True)
        seed += 1
    OUT.write_text(json.dumps({"tried": seed - FIRST_SEED, "plays": PLAYS, "brands": brands}, indent=1) + "\n")


if __name__ == "__main__":
    main()
