"""Does a better menu keep subscribers? A randomized test on invented subscribers, with the power to say no."""

from math import erf, sqrt

import numpy as np
from sklearn.linear_model import LogisticRegression

from .data import World, attributes, choose, utilities

SHOWN = 8


def outcomes(world: World, scores: np.ndarray, week: int, rng: np.random.Generator) -> tuple[np.ndarray, np.ndarray]:
    """Subscribers mostly browse the top of the menu; finding dishes they love there is what keeps them (simulator truth)."""
    menu = world.menus[week]
    attrs = np.array([attributes(d) for d in world.dishes])[menu]
    appeal = np.array([world.dishes[i]["appeal"] for i in menu])
    util = utilities(world.taste, attrs, appeal)
    top = np.argsort(-scores, axis=1, kind="stable")[:, :SHOWN]
    liked = util >= np.quantile(util, 0.8, axis=1, keepdims=True)
    fit = np.take_along_axis(liked, top, 1).mean(1)
    logit = 0.35 + 0.9 * fit - 0.35 * world.late + 0.012 * world.tenure
    retained = rng.random(len(fit)) < 1 / (1 + np.exp(-logit))
    visible = np.full_like(util, -50.0)
    np.put_along_axis(visible, top, np.take_along_axis(util, top, 1) + 1.0, 1)
    picked_fit = np.take_along_axis(liked, choose(rng, np.where(visible > -50, visible, util - 1.0)), 1).mean(1)
    return retained, picked_fit


def p_value(a: int, na: int, b: int, nb: int) -> float:
    pool = (a + b) / (na + nb)
    se = sqrt(pool * (1 - pool) * (1 / na + 1 / nb))
    if se == 0:
        return 1.0
    z = abs(a / na - b / nb) / se
    return 2 * (1 - 0.5 * (1 + erf(z / sqrt(2))))


def needed_per_arm(base: float, lift: float) -> int:
    """Two-proportion sample size at 5% two-sided significance and 80% power."""
    p2 = min(base + lift, 0.999)
    pbar = (base + p2) / 2
    return int(np.ceil((1.96 * sqrt(2 * pbar * (1 - pbar)) + 0.84 * sqrt(base * (1 - base) + p2 * (1 - p2))) ** 2 / lift**2))


def experiment(world: World, control: np.ndarray, treatment: np.ndarray, week: int, per_arm: int, seed: int, mde: float = 0.04) -> dict:
    rng = np.random.default_rng(seed)
    rc, fc = outcomes(world, control, week, rng)
    rt, ft = outcomes(world, treatment, week, rng)
    order = rng.permutation(len(rc))
    a, b = order[:per_arm], order[per_arm : 2 * per_arm]
    pc, pt = float(rc[a].mean()), float(rt[b].mean())
    se = sqrt(pc * (1 - pc) / per_arm + pt * (1 - pt) / per_arm)
    p = p_value(int(rc[a].sum()), per_arm, int(rt[b].sum()), per_arm)
    need = needed_per_arm(pc, mde)
    if p < 0.05 and pt > pc:
        verdict = "Ship: the personalized menu keeps more subscribers."
    elif per_arm < need:
        verdict = f"Keep running: detecting a {mde:.0%}-point lift needs about {need:,} subscribers per arm."
    else:
        verdict = "Do not ship: no retention difference at a sample large enough to see one."
    return {"per_arm": per_arm, "control_retention": pc, "treatment_retention": pt, "lift": pt - pc, "ci95": [pt - pc - 1.96 * se, pt - pc + 1.96 * se],
            "p_value": p, "needed_per_arm": need, "loved_picks_control": float(fc[a].mean()), "loved_picks_treatment": float(ft[b].mean()), "verdict": verdict}


def churn_drivers(world: World, fit: np.ndarray, retained: np.ndarray) -> list[dict]:
    """Which factors go with 4-week retention, per one standard deviation."""
    X = np.stack([fit, world.late.astype(float), world.tenure.astype(float)], 1)
    Z = (X - X.mean(0)) / X.std(0)
    coef = LogisticRegression(max_iter=300).fit(Z, retained).coef_[0]
    return [{"driver": n, "odds_ratio_per_sd": float(np.exp(c))} for n, c in zip(["menu fit in top 8", "late deliveries", "weeks subscribed"], coef, strict=True)]
