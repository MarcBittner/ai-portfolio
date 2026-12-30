"""A small logistic regression and the measures the release gate reads. Standard library only."""
from functools import lru_cache
from math import exp, log
from statistics import mean, pstdev

from .data import applicants

TODAY = ("deposits", "avg_balance", "overdraft_days")
CANDIDATES = ("low_days", "pay_swing", "since_pay", "prior_repaid", "area_index", "overdraft_after")
TEST_FROM = 9


def _solve(a, b):
    n = len(b)
    m = [row[:] + [b[i]] for i, row in enumerate(a)]
    for c in range(n):
        p = max(range(c, n), key=lambda r: abs(m[r][c]))
        m[c], m[p] = m[p], m[c]
        for r in range(c + 1, n):
            k = m[r][c] / m[c][c]
            m[r] = [x - k * y for x, y in zip(m[r], m[c])]
    x = [0.0] * n
    for r in reversed(range(n)):
        x[r] = (m[r][n] - sum(m[r][c] * x[c] for c in range(r + 1, n))) / m[r][r]
    return x


def _p(w, x):
    return 1 / (1 + exp(-max(-30.0, min(30.0, sum(a * b for a, b in zip(w, x))))))


@lru_cache(maxsize=128)
def fit(names):
    train = [a for a in applicants() if a["month"] < TEST_FROM and a["funded"]]
    mu = [mean(a["f"][n] for a in train) for n in names]
    sd = [pstdev([a["f"][n] for a in train]) or 1.0 for n in names]
    xs = [[1.0] + [(a["f"][n] - m) / s for n, m, s in zip(names, mu, sd)] for a in train]
    ys = [a["bad"] for a in train]
    k = len(names) + 1
    w = [0.0] * k
    for _ in range(7):
        g = [-0.5 * v for v in w]
        h = [[0.5 if i == j else 0.0 for j in range(k)] for i in range(k)]
        for x, y in zip(xs, ys):
            p = _p(w, x)
            e, v = y - p, p * (1 - p)
            for i in range(k):
                g[i] += e * x[i]
                vx, row = v * x[i], h[i]
                for j in range(i, k):
                    row[j] += vx * x[j]
        for i in range(k):
            for j in range(i):
                h[i][j] = h[j][i]
        w = [a + b for a, b in zip(w, _solve(h, g))]
    return {"names": names, "w": w, "mu": mu, "sd": sd}


def predict(m, a):
    return _p(m["w"], [1.0] + [(a["f"][n] - u) / s for n, u, s in zip(m["names"], m["mu"], m["sd"])])


def auc(ps, ys):
    order = sorted(range(len(ps)), key=ps.__getitem__)
    rank_sum = sum(r + 1 for r, i in enumerate(order) if ys[i])
    pos = sum(ys)
    return (rank_sum - pos * (pos + 1) / 2) / (pos * (len(ys) - pos))


def psi(a, b, bins=10):
    ref = sorted(a)
    edges = [ref[len(ref) * i // bins] for i in range(1, bins)]

    def shares(v):
        counts = [0] * bins
        for x in v:
            counts[sum(x > e for e in edges)] += 1
        return [max(c / len(v), 1e-4) for c in counts]

    return sum((q - p) * log(q / p) for p, q in zip(shares(a), shares(b)))


@lru_cache(maxsize=128)
def measure(names, approve=0.65):
    m = fit(names)
    people = applicants()
    train = [a for a in people if a["month"] < TEST_FROM]
    test = [a for a in people if a["month"] >= TEST_FROM]
    ptest = [predict(m, a) for a in test]
    cut = sorted(ptest)[int(len(ptest) * approve)]
    ok = [p < cut for p in ptest]
    rate = {g: mean(o for o, a in zip(ok, test) if a["group"] == g) for g in "AB"}
    seen = [(p, a["bad"]) for p, a in zip(ptest, test) if a["funded"]]
    approved_bad = [a["bad"] for o, a in zip(ok, test) if o and a["funded"]]
    unfunded = [(o, a["bad"]) for o, a in zip(ok, test) if not a["funded"]]
    return {
        "auc": auc([s[0] for s in seen], [s[1] for s in seen]),
        "psi": psi([predict(m, a) for a in train], ptest),
        "fair": min(rate.values()) / max(rate.values()),
        "approval": rate,
        "bad_rate": mean(approved_bad),
        "cut": cut,
        "unfunded_share": len(unfunded) / len(test),
        "unfunded_approved": sum(o for o, _ in unfunded),
        "months": [
            round(auc([p for p, a in zip(ptest, test) if a["month"] == mo and a["funded"]],
                      [a["bad"] for a in test if a["month"] == mo and a["funded"]]), 3)
            for mo in range(TEST_FROM, 13)
        ],
    }
