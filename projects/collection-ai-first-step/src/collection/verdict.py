"""Which step AI should draft first, judged by styles ready on the day.

The margins are fixed here, before any brand is judged.
"""

import dataclasses
import random

from .engine import draws, finishing_day, simulate
from .model import AI_STEPS, ASSUMPTIONS, STEPS

# Two results closer than this, in styles, are not told apart. A step must also add this many to count.
CLOSE = 2.0
PLAYS = 200
PLAY_SEED = 20270309


def with_ai(p, step, share=None, review_factor=None):
    """The same brand with AI drafting one step: less drafting, a named person's check, extra work it causes."""
    a = ASSUMPTIONS[step]
    share = a.share if share is None else share
    review_factor = a.review_factor if review_factor is None else review_factor
    work = {s: dict(v) for s, v in p.work.items()}
    drafter = max(work[step], key=work[step].get)
    work[step][drafter] *= 1 - share
    work[step][a.checker] = work[step].get(a.checker, 0.0) + a.check_hours
    if review_factor != 1.0:
        for role in work["review"]:
            work["review"][role] *= review_factor
    if a.approve_extra:
        work[step]["head_design"] = work[step].get("head_design", 0.0) + a.approve_extra
    return dataclasses.replace(p, work=work)


def play(p, plays=PLAYS, seed=PLAY_SEED):
    """Many plays of one collection. The same seed gives the same chance to every choice."""
    rng = random.Random(seed)
    n = len(p.arrivals)
    ready = 0
    waits = dict.fromkeys(STEPS, 0.0)
    hours = dict.fromkeys(STEPS, 0.0)
    stuck = dict.fromkeys(STEPS, 0.0)
    for _ in range(plays):
        r = simulate(p, draws(p, rng))
        ready += sum(finishing_day(t) <= p.deadline for t in r.finish)
        for s in STEPS:
            waits[s] += r.waits[s]
            hours[s] += r.hours[s]
            stuck[s] += r.stuck[s]
    return {
        "ready": ready / plays,
        # days of waiting for one style, all passes together
        "waits": {s: waits[s] / plays / n for s in STEPS},
        "hours": {s: hours[s] / plays for s in STEPS},
        "stuck": {s: stuck[s] / plays for s in STEPS},
    }


def decide(base, ready):
    order = sorted(ready, key=lambda s: -ready[s])
    best, second = order[0], order[1]
    if ready[best] - base < CLOSE:
        return {"kind": "none"}
    if ready[best] - ready[second] < CLOSE:
        return {"kind": "close", "steps": [best, second]}
    return {"kind": "step", "step": best}


def why_none(p, base, plays):
    half = dataclasses.replace(p, factory_days=p.factory_days / 2)
    return "factory" if play(half, plays)["ready"] - base >= CLOSE else "spread"


def hours_saved_per_style(p, step):
    """What the rule 'take the step where AI saves the most hours' looks at, checking already taken off."""
    return sum(sum(v.values()) for v in p.work.values()) - sum(sum(v.values()) for v in with_ai(p, step).work.values())


def most_hours_rule(p):
    return max(AI_STEPS, key=lambda s: hours_saved_per_style(p, s))


def lowest_share(p, step, base, ready, plays):
    """The smallest share of the drafting, in steps of 5 percent, at which this step is still the answer."""
    def holds(percent):
        trial = dict(ready, **{step: play(with_ai(p, step, share=percent / 100), plays)["ready"]})
        answer = decide(base, trial)
        return answer["kind"] == "step" and answer["step"] == step

    low, high = 0, round(ASSUMPTIONS[step].share * 20)
    while low < high:
        middle = (low + high) // 2
        if holds(middle * 5):
            high = middle
        else:
            low = middle + 1
    return high * 5


def run(p, plays=PLAYS):
    before = play(p, plays)
    choices = {}
    for step in AI_STEPS:
        out = play(with_ai(p, step), plays)
        out["hours_back"] = sum(before["hours"].values()) - sum(out["hours"].values())
        if ASSUMPTIONS[step].review_factor != 1.0 and out["ready"] < before["ready"]:
            out["repair_ready"] = play(with_ai(p, step, review_factor=1.0), plays)["ready"]
        choices[step] = out
    ready = {s: c["ready"] for s, c in choices.items()}
    answer = decide(before["ready"], ready)
    if answer["kind"] == "none":
        answer["reason"] = why_none(p, before["ready"], plays)
    elif answer["kind"] == "step":
        answer["lowest_share"] = lowest_share(p, answer["step"], before["ready"], ready, plays)
    return {"before": before, "choices": choices, "answer": answer, "rule": most_hours_rule(p)}
