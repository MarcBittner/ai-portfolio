"""Three ways to choose three of twelve, scored on portfolios whose truth is known: python -m paidoff.score"""

import numpy as np

from paidoff import maths, model
from paidoff.portfolios import IDEAS, WITH, Portfolio, generate

# The last two are this page's two parts, each by itself.
WAYS = ("before against after", "with against without", "this page", "correction alone", "cannot-tell rule alone")


def choose(p: Portfolio) -> dict[str, tuple[np.ndarray, float]]:
    """For each way: the three chosen, and the yearly value it would tell the board."""
    measured = [maths.measure(p.rows[i], WITH, "higher") for i in range(IDEAS)]

    def value(percent, which):
        return percent * p.money_per_percent[which] - p.cost[which]

    everyone = np.arange(IDEAS)
    estimates = {
        "before against after": value(np.array([m.before_after / m.base * 100 for m in measured]), everyone),
        "with against without": value(np.array([m.effect / m.base * 100 for m in measured]), everyone),
    }
    judged = np.array([i for i, m in enumerate(measured) if m.can_tell])
    draws = model.correct(
        np.array([measured[i].effect / measured[i].base * 100 for i in judged]),
        np.array([measured[i].se / measured[i].base * 100 * maths.t975(measured[i].df) / 1.96 for i in judged]),
        seed=2027,
    )
    ours = np.full(IDEAS, -np.inf)
    ours[judged] = value(draws.mean(axis=0), judged)
    estimates["this page"] = ours

    percent = np.array([m.effect / m.base * 100 for m in measured])
    wide = np.array([maths.t975(m.df) / 1.96 for m in measured])
    se = np.array([m.se / m.base * 100 for m in measured])
    estimates["correction alone"] = value(model.correct(percent, se * wide, seed=2027).mean(axis=0), everyone)
    tell = np.array([m.can_tell for m in measured])
    estimates["cannot-tell rule alone"] = np.where(tell, estimates["with against without"], -np.inf)

    out = {}
    for way, est in estimates.items():
        three = np.argsort(-est)[: model.TOP]
        out[way] = (three, float(est[three].sum()))
    return out


def score() -> dict[str, dict[str, dict[str, float]]]:
    """Mean per noise level: true value of the three chosen, and told less true."""
    sums: dict = {}
    for p in generate():
        truth = p.true_value()
        level = sums.setdefault(p.level, {w: {"true": [], "over": []} for w in (*WAYS, "knowing the truth")})
        for way, (three, told) in choose(p).items():
            level[way]["true"].append(truth[three].sum())
            level[way]["over"].append(told - truth[three].sum())
        level["knowing the truth"]["true"].append(np.sort(truth)[-model.TOP :].sum())
        level["knowing the truth"]["over"].append(0.0)
    return {lv: {w: {k: float(np.mean(v)) for k, v in d.items()} for w, d in ways.items()}
            for lv, ways in sums.items()}


if __name__ == "__main__":
    for lv, ways in score().items():
        for way, got in ways.items():
            print(f"{lv:9} {way:22} true ${got['true'] / 1e6:.2f}m  told minus true ${got['over'] / 1e6:+.2f}m")
