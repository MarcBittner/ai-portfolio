"""Compare what a live model predicted with outcomes that are still arriving, and say what to do about it."""
from dataclasses import dataclass, replace

import numpy as np
from scipy.optimize import brentq
from scipy.special import chdtrc, ndtr

from .delay import filed_share, share_variance, speed_test

MIN_EXPECTED = 20  # fewer expected outcomes than this cannot tell a 25% error from luck
MIN_HISTORY = 30
SPEED_Z = 2.58  # two-sided 1%
SPREAD_P = 0.01


@dataclass
class Log:
    """One row per scored case. Days are ordinals; delay is -1 when no outcome is on file."""
    day: np.ndarray
    score: np.ndarray
    delay: np.ndarray
    segment: np.ndarray
    names: list[str]
    x: np.ndarray
    features: list[str]
    finished_through: int = 0  # last date anywhere in the file: outcomes were still being collected then

    def rows(self, mask):
        return replace(self, day=self.day[mask], score=self.score[mask], delay=self.delay[mask],
                       segment=self.segment[mask], x=self.x[mask])


@dataclass(frozen=True)
class Settings:
    as_of: int  # today: nothing filed later is used
    window_end: int  # last day of the cases under review
    weeks: int  # length of the period under review
    tolerance: float  # 0.25: a quarter more or a quarter fewer outcomes than predicted is acceptable
    window: int  # days in which an outcome can be filed

    @property
    def window_start(self):
        return self.window_end - 7 * self.weeks + 1


def logit(p):
    return np.log(p / (1 - p))


def sigmoid(z):
    return 1 / (1 + np.exp(-z))


def known_by(log, as_of):
    """Delays as they stood on that day: an outcome filed later is not there yet."""
    return np.where((log.delay >= 0) & (log.day + log.delay <= as_of), log.delay, -1)


def shares(log, s):
    """Filing speed learned only from cases before the period under review, so the test stays independent."""
    past = log.rows(log.day < s.window_start)
    delay = known_by(past, s.as_of)
    seen = delay >= 0
    if np.count_nonzero(seen) < MIN_HISTORY or not np.any(s.as_of - past.day >= s.window):
        raise ValueError(f"Not enough older cases: the desk needs at least {MIN_HISTORY} outcomes from before the "
                         f"period under review, and cases at least {s.window} days old, to learn how fast "
                         "outcomes are filed.")
    age = s.as_of - past.day[seen]
    return filed_share(delay[seen], age, s.window), share_variance(delay[seen], age, s.window)


def ratio_line(y, score, share, var):
    expected = float(np.sum(score * share))
    total = float(np.sum(score))
    seen = int(np.sum(y))
    spread = float(np.sum(score * share * np.sqrt(var)) / expected) if expected else 0.0
    # Half an outcome is added on both sides so that zero seen still gives a finite interval.
    centre = (seen + 0.5) / (expected + 0.5)
    se = (1 / (seen + 0.5) + spread**2) ** 0.5
    return {"cases": len(y), "seen": seen, "expected_now": expected, "expected_total": total,
            "ratio": seen / expected if expected else None, "log_ratio": float(np.log(centre)), "se": se,
            "low": float(centre * np.exp(-1.96 * se)), "high": float(centre * np.exp(1.96 * se)),
            "filed_part": expected / total if total else 0.0}


def holm(p):
    order = np.argsort(p)
    out, worst = [0.0] * len(p), 0.0
    for rank, i in enumerate(order):
        worst = max(worst, min(1.0, float(p[i]) * (len(p) - rank)))
        out[i] = worst
    return out


def spread_test(lines):
    """Cochran's Q: is one common error enough, or do the groups differ from each other?"""
    usable = [g for g in lines if g["expected_now"] >= 5]
    if len(usable) < 2:
        return 1.0
    w = np.array([g["se"] ** -2 for g in usable])
    r = np.array([g["log_ratio"] for g in usable])
    q = float(np.sum(w * (r - np.sum(w * r) / np.sum(w)) ** 2))
    return float(chdtrc(len(usable) - 1, q))


def calibration_shift(y, score, share):
    """The one number added to every score's log-odds that makes expected equal to seen."""
    z, seen = logit(score), float(np.sum(y))
    gap = lambda d: float(np.sum(sigmoid(z + d) * share)) - seen
    return float(brentq(gap, -6, 6)) if gap(-6) < 0 < gap(6) else 0.0


def judge(overall, groups, spread_p, speed_z, finished_only, tolerance, until):
    pct = f"{round(tolerance * 100)}%"
    low, high = 1 / (1 + tolerance), 1 + tolerance

    def outside(g):
        return g["p"] < 0.05 and g["ratio"] is not None and not low <= g["ratio"] <= high

    if not finished_only and abs(speed_z) > SPEED_Z:
        change = "faster" if speed_z < 0 else "slower"
        return {"action": "wait", "until": until, "segments": [],
                "why": f"Outcomes are being filed {change} than before. Until these cases are finished, more outcomes "
                       "and earlier outcomes look the same. A retrain now would learn the filing speed, "
                       "not the risk."}
    if finished_only and overall["expected_now"] < MIN_EXPECTED or overall["expected_total"] < MIN_EXPECTED:
        return {"action": "wait", "until": None, "segments": [],
                "why": f"The model predicts only {overall['expected_total']:.1f} outcomes for this period in total. "
                       f"Below {MIN_EXPECTED} a real error cannot be told from luck, and waiting does not change "
                       "that. Put more weeks under review."}
    if overall["expected_now"] < MIN_EXPECTED:
        return {"action": "wait", "until": until, "segments": [],
                "why": f"Only {overall['expected_now']:.1f} outcomes are expected by today. Below {MIN_EXPECTED} "
                       "a real error cannot be told from luck."}
    segments = [g for g in groups if g["kind"] == "segment"]
    off = [g["name"] for g in segments if outside(g)]
    if spread_p < SPREAD_P and any(outside(g) for g in groups):
        if off and len(off) < len(segments):
            where = f"{' and '.join(off)} {'is' if len(off) == 1 else 'are'} clearly off, the other segments are not"
        else:
            where = "the groups below are off by different amounts"
        return {"action": "retrain", "until": None, "segments": off,
                "why": f"The error is not the same everywhere: {where}. One correction for all "
                       "cases would fix one group and break another."}
    if not low <= overall["ratio"] <= high and not overall["low"] <= 1 <= overall["high"]:
        return {"action": "recalibrate", "until": None, "segments": [],
                "why": f"Outcomes run at {overall['ratio']:.2f} times the prediction, and no group clearly "
                       "differs from the others. That points to a wrong level, not a wrong ranking, so one number "
                       "should fix it."}
    timing = "All outcomes for this period are in." if finished_only else "Outcomes not filed yet are allowed for."
    if overall["low"] >= low and overall["high"] <= high:
        proof = f"The model is within your {pct} limit, and so is the whole 95% interval."
    else:
        proof = (f"The model cannot be shown to be outside your {pct} limit. The 95% interval still reaches from "
                 f"{overall['low']:.2f} to {overall['high']:.2f}, so look again next week.")
    return {"action": "hold", "until": None, "segments": [], "why": f"{timing} {proof}"}


def review(log, s):
    share, var = shares(log, s)
    period = (log.day >= s.window_start) & (log.day <= s.window_end) & (log.day <= s.as_of)
    if not period.any():
        raise ValueError("No scored cases in the period under review.")
    cur = log.rows(period)
    age = np.minimum(s.as_of - cur.day, s.window)
    y = known_by(cur, s.as_of) >= 0
    f, v = share[age], var[age]
    finished_only = bool(age.min() >= s.window)

    overall = ratio_line(y, cur.score, f, v)
    segments = [{"name": n, "kind": "segment", **ratio_line(*(a[cur.segment == i] for a in (y, cur.score, f, v)))}
                for i, n in enumerate(log.names) if np.any(cur.segment == i)]
    cuts = np.quantile(cur.score, [1 / 3, 2 / 3])
    band = np.searchsorted(cuts, cur.score)
    bands = [{"name": n, "kind": "band", **ratio_line(*(a[band == i] for a in (y, cur.score, f, v)))}
             for i, n in enumerate(["Lowest scores", "Middle scores", "Highest scores"]) if np.any(band == i)]
    for family in (segments, bands):
        for g, p in zip(family, holm([2 * ndtr(-abs(g["log_ratio"]) / g["se"]) for g in family]), strict=True):
            g["p"] = p
    spread_p = min(1.0, 2 * min(spread_test(segments), spread_test(bands)))

    judged = (log.day <= s.window_end) & (log.day <= s.as_of)
    delay = known_by(log, s.as_of)
    filed = judged & (delay >= 0)
    speed_z = speed_test(delay[filed], s.as_of - log.day[filed], log.day[filed] >= s.window_start, s.window)

    plain_ratio = overall["seen"] / overall["expected_total"]
    shift = calibration_shift(y, cur.score, f)
    return {
        "as_of": s.as_of, "window_start": s.window_start, "window_end": s.window_end,
        "plain": {"ratio": plain_ratio, "alarm": not 1 / (1 + s.tolerance) <= plain_ratio <= 1 + s.tolerance},
        "overall": overall, "groups": segments + bands, "spread_p": spread_p,
        "speed": speed_facts(log, s, speed_z), "finished_only": finished_only,
        "shift": shift, "share": share.round(4).tolist(), "weeks": weekly(log, s, share),
        "verdict": judge(overall, segments + bands, spread_p, speed_z, finished_only, s.tolerance,
                         s.window_end + s.window),
    }


def speed_facts(log, s, z):
    """The same change in plain numbers: of the outcomes filed by day h, how many were in by half of that."""
    h = max(2, s.window // 3)
    delay, age = known_by(log, s.as_of), s.as_of - log.day
    use = (delay >= 0) & (delay <= h) & (age >= h) & (log.day <= s.window_end)
    out = {"z": float(z), "changed": abs(float(z)) > SPEED_Z, "by_day": h, "half_day": h // 2}
    for name, group in (("before", use & (log.day < s.window_start)), ("recent", use & (log.day >= s.window_start))):
        n = int(np.count_nonzero(group))
        out[name] = {"outcomes": n, "early": int(np.count_nonzero(group & (delay <= h // 2)))}
    return out


def weekly(log, s, share, count=16):
    out = []
    delay = known_by(log, s.as_of)
    for w in range(count - 1, -1, -1):
        end = s.window_end - 7 * w
        rows = (log.day > end - 7) & (log.day <= end)
        if not rows.any():
            continue
        score, n = log.score[rows], int(np.count_nonzero(rows))
        f = share[np.minimum(s.as_of - log.day[rows], s.window)]
        part = float(np.sum(score * f) / np.sum(score))
        seen = int(np.count_nonzero(delay[rows] >= 0))
        out.append({"end": int(end), "cases": n, "predicted": float(np.sum(score)), "seen": seen, "filed_part": part,
                    "estimate": seen / part if part >= 0.15 else None, "review": bool(end > s.window_end - 7 * s.weeks)})
    return out
