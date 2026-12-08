"""Geo-holdout incrementality test on synthetic weekly revenue by region."""

from __future__ import annotations

import math
import random
from statistics import NormalDist

UNDERPOWERED_MDE = 0.04

SCENARIOS = {
    "video": dict(
        title="Streaming video campaign", channel="streaming video", geos=20, pre=12, post=6,
        weekly_spend=6000, true_lift=0.045, platform_roas=3.1,
        blurb="Ten regions get a new streaming-video flight, ten are held out."),
    "brand_search": dict(
        title="Branded search ads", channel="branded search", geos=20, pre=12, post=6,
        weekly_spend=4000, true_lift=0.0, platform_roas=6.4,
        blurb="Ads on the company's own name. The platform claims a huge return; the holdout asks whether those buyers would have come anyway."),
    "small": dict(
        title="Podcast sponsorship, small test", channel="podcast sponsorship", geos=8, pre=8, post=4,
        weekly_spend=6000, true_lift=0.03, platform_roas=2.2,
        blurb="Only eight regions and four weeks. Is that enough to tell?"),
}


def make_panel(scn: dict, seed: int, true_lift: float | None = None) -> dict:
    rng = random.Random(seed)
    g, pre, post = scn["geos"], scn["pre"], scn["post"]
    lift = scn["true_lift"] if true_lift is None else true_lift
    levels = [rng.lognormvariate(math.log(200_000), 0.5) for _ in range(g)]
    shock = [rng.gauss(0, 0.04) for _ in range(pre + post)]
    drift = [rng.gauss(0, 0.002) for _ in range(g)]
    order = sorted(range(g), key=lambda i: levels[i])
    treated: set[int] = set()
    for k in range(0, g - 1, 2):
        treated.add(order[k + rng.randrange(2)])
    rev = []
    for i in range(g):
        row = []
        for w in range(pre + post):
            v = levels[i] * (1 + shock[w] + drift[i] * w) * (1 + rng.gauss(0, 0.03))
            if i in treated and w >= pre:
                v *= 1 + lift
            row.append(v)
        rev.append(row)
    return {"revenue": rev, "treated": sorted(treated), "pre": pre, "post": post, "levels": levels,
            "weekly_spend": scn["weekly_spend"]}


def _pct_changes(panel: dict) -> list[float]:
    pre, post = panel["pre"], panel["post"]
    return [math.fsum(r[pre:]) / post / (math.fsum(r[:pre]) / pre) - 1 for r in panel["revenue"]]


def _effect(pct: list[float], treated: set[int]) -> float:
    t = [p for i, p in enumerate(pct) if i in treated]
    c = [p for i, p in enumerate(pct) if i not in treated]
    return math.fsum(t) / len(t) - math.fsum(c) / len(c)


def _pctl(xs: list[float], q: float) -> float:
    xs = sorted(xs)
    return xs[min(len(xs) - 1, max(0, int(q * len(xs))))]


def mde(sd: float, n_treated: int, n_control: int) -> float:
    nd = NormalDist()
    return (nd.inv_cdf(0.975) + nd.inv_cdf(0.8)) * sd * math.sqrt(1 / n_treated + 1 / n_control)


def analyze(panel: dict, reps: int = 2000, seed: int = 11) -> dict:
    pct = _pct_changes(panel)
    treated = set(panel["treated"])
    ctl = [i for i in range(len(pct)) if i not in treated]
    eff = _effect(pct, treated)
    rng = random.Random(seed)
    idx = list(range(len(pct)))
    nt = len(treated)
    extreme = 0
    for _ in range(reps):
        rng.shuffle(idx)
        if abs(_effect(pct, set(idx[:nt]))) >= abs(eff) - 1e-12:
            extreme += 1
    p = (extreme + 1) / (reps + 1)
    tl = sorted(treated)
    boots = []
    for _ in range(reps):
        bt = [pct[rng.choice(tl)] for _ in tl]
        bc = [pct[rng.choice(ctl)] for _ in ctl]
        boots.append(math.fsum(bt) / len(bt) - math.fsum(bc) / len(bc))
    lo, hi = _pctl(boots, 0.025), _pctl(boots, 0.975)
    pre, post = panel["pre"], panel["post"]
    base = math.fsum(math.fsum(panel["revenue"][i][:pre]) / pre for i in tl) * post
    spend = panel["weekly_spend"] * nt * post
    sd = math.sqrt(math.fsum((x - math.fsum(pct) / len(pct)) ** 2 for x in pct) / (len(pct) - 1))
    res = {
        "lift": eff, "lift_ci": (lo, hi), "p_value": p,
        "incremental_revenue": eff * base, "revenue_ci": (lo * base, hi * base),
        "spend": spend, "iroas": eff * base / spend, "iroas_ci": (lo * base / spend, hi * base / spend),
        "mde": mde(sd, nt, len(ctl)), "treated": nt, "control": len(ctl),
        "pre": pre, "post": post,
    }
    res["verdict"], res["verdict_text"] = verdict(res)
    return res


def verdict(r: dict) -> tuple[str, str]:
    if r["p_value"] < 0.05 and r["lift_ci"][0] > 0:
        if r["iroas_ci"][0] >= 1:
            return "pays_back", "Real lift, and even the low end of the range returns more than it costs."
        return "lift_unproven_payback", "Real lift, but the range includes returns below break-even."
    if r["mde"] > UNDERPOWERED_MDE:
        return "underpowered", (
            f"No detectable lift, but this design can only see lifts above {r['mde']:.1%}. "
            "The test is too small to rule a smaller effect in or out.")
    return "no_lift", "No detectable lift. The design could have seen a lift this large, so spend here looks non-incremental."


def design_mde(geos: int, pre: int, post: int, seed: int = 5) -> float:
    scn = dict(SCENARIOS["video"], geos=geos, pre=pre, post=post)
    pct = _pct_changes(make_panel(scn, seed, true_lift=0.0))
    m = math.fsum(pct) / len(pct)
    sd = math.sqrt(math.fsum((x - m) ** 2 for x in pct) / (len(pct) - 1))
    return mde(sd, geos // 2, geos - geos // 2)
