"""The comparison: the same plan, the same week of pregnancy, similar mothers.

A frame holds one row per pregnancy of one plan. Days count from the start of the pregnancy.
"""

from dataclasses import dataclass

import numpy as np
import pandas as pd
import statsmodels.api as sm
from sklearn.linear_model import LogisticRegression

FIRST_WEEK, LAST_WEEK = 8, 36
N_WEEKS = LAST_WEEK - FIRST_WEEK + 1
EXACT = ("earlier_early", "twins")
STILL = ("age", "distance", "earlier", "earlier_early", "twins")
BY_WEEK = ("bp", "diab", "er")
FEATURES = STILL + BY_WEEK
NAMES = {
    "age": "age",
    "distance": "distance to the clinic",
    "earlier": "earlier births",
    "earlier_early": "an earlier early birth",
    "twins": "twins",
    "bp": "high blood pressure",
    "diab": "diabetes",
    "er": "emergency visits before",
}
CALIPER_SHARE = 0.2


@dataclass(frozen=True)
class Pair:
    week: int
    member: int  # row of the frame
    other: int


@dataclass
class Pairs:
    pairs: list
    unmatched: list  # (week, member row): no similar mother was found
    outside: list  # member rows who joined before week 8, after week 36 or while not covered


def features(f: pd.DataFrame) -> dict:
    """Each feature as an array of mothers by weeks 8 to 36, holding what was known before that week."""
    n = len(f)
    week_start = np.arange(FIRST_WEEK, LAST_WEEK + 1) * 7
    at = {name: np.repeat(f[name].to_numpy(float)[:, None], N_WEEKS, axis=1) for name in STILL}
    at["bp"] = (f["bp_day"].to_numpy(float)[:, None] < week_start).astype(float)
    at["diab"] = (f["diab_day"].to_numpy(float)[:, None] < week_start).astype(float)
    er = np.zeros((n, N_WEEKS))
    for row, days in enumerate(f["er_days"]):
        for day in days:
            er[row] += day < week_start
    at["er"] = er
    return at


def pregnant_and_covered(f: pd.DataFrame, day: float) -> np.ndarray:
    end = f["end_day"].to_numpy(float)
    covered = (f["cover_from"].to_numpy(float) <= day) & (day <= f["cover_to"].to_numpy(float))
    return covered & (np.isnan(end) | (end > day))


def join_score(f: pd.DataFrame, at: dict) -> tuple[np.ndarray, float]:
    """Log-odds of becoming a member in each week, and the widest difference a pair may have."""
    member_day = f["member_day"].to_numpy(float)
    at_risk = np.stack(
        [
            pregnant_and_covered(f, w * 7) & (np.isnan(member_day) | (member_day >= w * 7))
            for w in range(FIRST_WEEK, LAST_WEEK + 1)
        ],
        axis=1,
    )
    joins = np.stack([member_day < w * 7 + 7 for w in range(FIRST_WEEK, LAST_WEEK + 1)], axis=1)
    x = np.stack([at[name] for name in FEATURES], axis=2)
    x = (x - x[at_risk].mean(axis=0)) / np.maximum(x[at_risk].std(axis=0), 1e-9)
    weeks = np.broadcast_to(np.eye(N_WEEKS), (len(f), N_WEEKS, N_WEEKS))
    design = np.concatenate([weeks, x], axis=2)
    # Solved to the end and rounded, so that another processor pairs the same mothers.
    model = LogisticRegression(C=1e4, fit_intercept=False, solver="newton-cholesky", tol=1e-9, max_iter=100)
    model.fit(design[at_risk], joins[at_risk])
    score = np.round(design @ model.coef_[0], 6)
    return score, float(CALIPER_SHARE * score[at_risk].std())


def _nearest(value: float, pool: np.ndarray, values: np.ndarray, free: np.ndarray, caliper: float):
    gap = np.where(free[pool], np.abs(values - value), np.inf)
    if not len(gap):
        return None
    best = int(gap.argmin())
    return int(pool[best]) if gap[best] <= caliper else None


def pair(f: pd.DataFrame, score: np.ndarray, caliper: float, seed: int) -> Pairs:
    """Week by week, one similar mother for each new member, from those still pregnant and not members.

    A mother who joins later may stand in for an earlier week, and stays there as she was.
    """
    rng = np.random.default_rng(seed)
    member_day = f["member_day"].to_numpy(float)
    end = f["end_day"].to_numpy(float)
    cover_from, cover_to = f["cover_from"].to_numpy(float), f["cover_to"].to_numpy(float)
    stratum = (f[EXACT[0]] * 2 + f[EXACT[1]]).to_numpy(int)
    joined = ~np.isnan(member_day)
    week_of = np.where(joined, np.nan_to_num(member_day) // 7, -1).astype(int)
    usable = joined & (week_of >= FIRST_WEEK) & (week_of <= LAST_WEEK)
    usable &= (cover_from <= np.nan_to_num(member_day)) & (np.nan_to_num(member_day) <= cover_to)
    out = Pairs([], [], [int(i) for i in np.flatnonzero(joined & ~usable)])

    for week in range(FIRST_WEEK, LAST_WEEK + 1):
        new = np.flatnonzero(usable & (week_of == week))
        if not len(new):
            continue
        # Who can stand in at some day of this week; the exact day is checked for each member.
        open_ = (np.isnan(member_day) | (member_day > week * 7)) & (np.isnan(end) | (end > week * 7))
        pools = [np.flatnonzero(open_ & (stratum == s)) for s in range(4)]
        free = np.ones(len(f), bool)
        for m in rng.permutation(new):
            day = member_day[m]
            pool = pools[stratum[m]]
            ok = (np.isnan(member_day[pool]) | (member_day[pool] > day)) & (np.isnan(end[pool]) | (end[pool] > day))
            ok &= (cover_from[pool] <= day) & (day <= cover_to[pool])
            pool = pool[ok]
            found = _nearest(score[m, week - FIRST_WEEK], pool, score[pool, week - FIRST_WEEK], free, caliper)
            if found is None:
                out.unmatched.append((week, int(m)))
            else:
                free[found] = False
                out.pairs.append(Pair(week, int(m), found))
    return out


def _sides(pairs: list) -> tuple[np.ndarray, np.ndarray]:
    return (np.array([p.member for p in pairs], dtype=int), np.array([p.other for p in pairs], dtype=int))


def tally(f: pd.DataFrame, pairs: list) -> dict:
    members, others = _sides(pairs)
    outcome = f["outcome"].to_numpy()
    early = (outcome == "birth") & (np.nan_to_num(f["end_week"].to_numpy(float), nan=99) < 37)

    def both(flag):
        return {"members": int(flag[members].sum()), "others": int(flag[others].sum())}

    return {
        "pairs": len(pairs),
        "births": both(outcome == "birth"),
        "early": both(early),
        "not_known": both(outcome == "not known"),
        "ended_before_20": both(outcome == "ended before week 20"),
    }


def difference(f: pd.DataFrame, pairs: list) -> dict:
    """Early births per 100 births, members against the others, with a 95% range grouped by mother."""
    members, others = _sides(pairs)
    rows = np.concatenate([members, others])
    member = np.concatenate([np.ones(len(members)), np.zeros(len(others))])
    born = f["outcome"].to_numpy()[rows] == "birth"
    rows, member = rows[born], member[born]
    early = (f["end_week"].to_numpy(float)[rows] < 37).astype(float)
    mother = pd.factorize(f["person_id"].to_numpy()[rows])[0]
    fit = sm.OLS(early, sm.add_constant(member)).fit(cov_type="cluster", cov_kwds={"groups": mother})
    low, high = fit.conf_int()[1]
    return {
        "members_per_100": 100 * float(early[member == 1].mean()),
        "others_per_100": 100 * float(early[member == 0].mean()),
        "diff": 100 * float(fit.params[1]),
        "low": 100 * float(low),
        "high": 100 * float(high),
        "se": 100 * float(fit.bse[1]),
    }


def cost_difference(f: pd.DataFrame, pairs: list, fee: float, seed: int, draws: int = 2000) -> dict:
    """Cost per birth with the program's fee added for members. The range resamples whole mothers.

    No large bill is cut off.
    """
    members, others = _sides(pairs)
    counts = (f["outcome"].to_numpy() == "birth") & f["bills_complete"].to_numpy(bool)
    members, others = members[counts[members]], others[counts[others]]
    cost = f["cost"].to_numpy(float)
    mother = pd.factorize(f["person_id"])[0]
    size = mother.max() + 1
    sums = np.stack(
        [
            np.bincount(mother[members], cost[members] + fee, size),
            np.bincount(mother[members], None, size),
            np.bincount(mother[others], cost[others], size),
            np.bincount(mother[others], None, size),
        ],
        axis=1,
    )
    sums = sums[(sums[:, 1] + sums[:, 3]) > 0]
    rng = np.random.default_rng(seed)
    n = len(sums)
    results = []
    for _ in range(draws):
        total = np.bincount(rng.integers(0, n, n), minlength=n) @ sums
        if total[1] and total[3]:  # a draw from very few mothers may miss one side
            results.append(total[0] / total[1] - total[2] / total[3])
    low, high = np.percentile(results, [2.5, 97.5])
    total = sums.sum(axis=0)
    return {
        "members": float(total[0] / total[1]),
        "others": float(total[2] / total[3]),
        "diff": float(total[0] / total[1] - total[2] / total[3]),
        "low": float(low),
        "high": float(high),
    }


def balance(f: pd.DataFrame, at: dict, pairs: list) -> dict:
    """Standardized mean difference of each feature after matching, against the spread among all members."""
    members, others = _sides(pairs)
    column = np.array([p.week - FIRST_WEEK for p in pairs], dtype=int)
    joined = ~np.isnan(f["member_day"].to_numpy(float))
    gaps = {}
    for name in FEATURES:
        a, b = at[name][members, column], at[name][others, column]
        spread = at[name][joined].std()
        gap = a.mean() - b.mean()
        gaps[name] = float(gap / spread) if spread > 0 else float(gap != 0)
    return gaps


def week_by_week(f: pd.DataFrame, seed: int) -> dict:
    at = features(f)
    score, caliper = join_score(f, at)
    found = pair(f, score, caliper, seed)
    return {"at": at, "matched": found, "gaps": balance(f, at, found.pairs), **difference(f, found.pairs)}


def last_quarters_way(f: pd.DataFrame, seed: int) -> dict:
    """Members against mothers who never joined, of the same age and history, whatever the week.

    Same features (as known at week 8), same exact answers, same caliper. Only the week is missing,
    so a mother who gave birth before she could have joined counts against "not joining".
    """
    at = features(f)
    x = np.stack([at[name][:, 0] for name in FEATURES], axis=1)
    x = (x - x.mean(axis=0)) / np.maximum(x.std(axis=0), 1e-9)
    joined = ~np.isnan(f["member_day"].to_numpy(float))
    model = LogisticRegression(C=1e4, solver="newton-cholesky", tol=1e-9, max_iter=100).fit(x, joined)
    score = np.round(model.decision_function(x), 6)
    caliper = CALIPER_SHARE * score.std()
    stratum = (f[EXACT[0]] * 2 + f[EXACT[1]]).to_numpy(int)
    rng = np.random.default_rng(seed)
    free = np.ones(len(f), bool)
    pools = [np.flatnonzero(~joined & (stratum == s)) for s in range(4)]
    pairs = []
    for m in rng.permutation(np.flatnonzero(joined)):
        pool = pools[stratum[m]]
        found = _nearest(score[m], pool, score[pool], free, caliper)
        if found is not None:
            free[found] = False
            pairs.append(Pair(FIRST_WEEK, int(m), found))
    return {"pairs": pairs, **difference(f, pairs)}
