"""Treatment response, defined explicitly, with the missing-visit rule as a visible choice."""

from collections import defaultdict

import numpy as np
from sklearn.linear_model import LogisticRegression

from .data import DIAGNOSES, PATTERNS

THRESHOLD = {"MADRS": 0.50, "BPRS": 0.30}
REMISSION = {"MADRS": 10, "BPRS": 31}
MISSING_RULES = {
    "observed": "Use only visits that happened",
    "carry": "Carry the last score forward",
    "nonresponse": "Count a missed visit as not responding",
}


def classify(visits, scale, week=24, rule="observed", strictness=1.0):
    """visits: {week: score}. Response must hold at two consecutive scheduled visits."""
    base = visits[0]
    cut = 1 - THRESHOLD[scale] * strictness
    due = list(range(2, week + 1, 2))
    series, last = [], base
    for w in due:
        if w in visits:
            last = visits[w]
            series.append(last)
        elif rule == "carry":
            series.append(last)
        elif rule == "nonresponse":
            series.append(base)
    if len(series) < 2 or (rule == "observed" and not ({week, week - 2} & visits.keys())):
        return "not measurable"
    met = [s / base <= cut for s in series]
    sustained = [a and b for a, b in zip(met, met[1:], strict=False)]
    if sustained[-1]:
        return "remission" if max(series[-2:]) <= REMISSION[scale] else "response"
    if any(sustained) and not met[-1]:
        return "relapse"
    if series[-1] / base <= 1 - THRESHOLD[scale] * strictness / 2:
        return "partial"
    return "non-response"


def by_patient(tables):
    out = defaultdict(dict)
    for pid, week, score in tables["visits"]:
        out[pid][week] = score
    return out


def response_table(tables, week=24, rule="observed", strictness=1.0):
    visits = by_patient(tables)
    counts = defaultdict(lambda: defaultdict(int))
    agree = defaultdict(lambda: [0, 0])
    for pid, dx, scale, _failed, _aug, pattern in tables["patients"]:
        status = classify(visits[pid], scale, week, rule, strictness)
        counts[dx][status] += 1
        if status != "not measurable" and week >= 24:
            truth = PATTERNS[pattern] in ("early response", "slow response")
            agree[dx][0] += (status in ("response", "remission")) == truth
            agree[dx][1] += 1
    rows = []
    for dx, (scale, _) in DIAGNOSES.items():
        c = counts[dx]
        n = sum(c.values())
        measured = n - c["not measurable"]
        rows.append({
            "diagnosis": dx, "scale": scale, "patients": n, "measured": measured,
            "response_rate": (c["response"] + c["remission"]) / measured if measured else None,
            "agreement": agree[dx][0] / agree[dx][1] if agree[dx][1] else None,
            **{k: c[k] for k in ("remission", "response", "partial", "non-response", "relapse", "not measurable")},
        })
    return rows


def built_in_effect(tables, week=24):
    """What the generator put in: response with the augmentation minus without, for the same patients."""
    def responds(visits, scale):
        return classify(visits, scale, week, "carry") in ("response", "remission")

    return float(np.mean([int(responds(w, s)) - int(responds(wo, s)) for s, wo, w in tables["counterfactual"]]))


def augmentation_effect(tables, week=24, seed=3):
    """Effect of the medication augmentation on response: naive vs adjusted for who got it."""
    visits = by_patient(tables)
    base_mean = {s: np.mean([visits[p[0]][0] for p in tables["patients"] if p[2] == s]) for s in THRESHOLD}
    x, t, y = [], [], []
    for pid, dx, scale, failed, aug, _ in tables["patients"]:
        status = classify(visits[pid], scale, week, "carry")
        x.append([failed, (visits[pid][0] - base_mean[scale]) / 7, *[dx == d for d in DIAGNOSES]])
        t.append(aug)
        y.append(status in ("response", "remission"))
    x, t, y = np.array(x, float), np.array(t), np.array(y, float)

    def estimate(i):
        xi, ti, yi = x[i], t[i], y[i]
        e = np.clip(LogisticRegression().fit(xi, ti).predict_proba(xi)[:, 1], 0.05, 0.95)
        m1, m0 = (LogisticRegression().fit(xi[ti == a], yi[ti == a]).predict_proba(xi)[:, 1] for a in (1, 0))
        w1, w0 = ti / e, (1 - ti) / (1 - e)
        # Doubly robust: right if either the treatment model or the outcome model is right.
        adjusted = np.mean(m1 - m0) + (w1 @ (yi - m1)) / w1.sum() - (w0 @ (yi - m0)) / w0.sum()
        return yi[ti == 1].mean() - yi[ti == 0].mean(), adjusted

    rng = np.random.default_rng(seed)
    naive, adjusted = estimate(np.arange(len(y)))
    boots = np.array([estimate(rng.integers(0, len(y), len(y))) for _ in range(200)])
    lo, hi = np.percentile(boots, [2.5, 97.5], axis=0)
    return {
        "treated": int(t.sum()), "untreated": int(len(t) - t.sum()), "built_in": built_in_effect(tables, week),
        "naive": {"difference": float(naive), "low": float(lo[0]), "high": float(hi[0])},
        "adjusted": {"difference": float(adjusted), "low": float(lo[1]), "high": float(hi[1])},
        "failed_trials_treated": float(x[t == 1, 0].mean()), "failed_trials_untreated": float(x[t == 0, 0].mean()),
    }
