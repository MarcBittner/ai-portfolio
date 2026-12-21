"""Least-squares price model in plain Python, with a feature registry the promotion gate reads."""

import math

FEATURES = {
    "ln_sqft": {"fn": lambda r: math.log(max(r["sqft"], 1)), "at_scoring": True},
    "beds": {"fn": lambda r: float(r["beds"]), "at_scoring": True},
    "age": {"fn": lambda r: float(r["age"]), "at_scoring": True},
    "hood_N2": {"fn": lambda r: float(r["hood"] == "N2"), "at_scoring": True},
    "hood_N3": {"fn": lambda r: float(r["hood"] == "N3"), "at_scoring": True},
    "hood_N4": {"fn": lambda r: float(r["hood"] == "N4"), "at_scoring": True},
    "condition": {"fn": lambda r: r["cond"], "at_scoring": True},
    "ln_list_price": {"fn": lambda r: math.log(r["list_price"]), "at_scoring": False},
}
BASE = ["ln_sqft", "beds", "age", "hood_N2", "hood_N3", "hood_N4"]


def _solve(a: list[list[float]], b: list[float]) -> list[float]:
    n = len(b)
    m = [row[:] + [b[i]] for i, row in enumerate(a)]
    for c in range(n):
        p = max(range(c, n), key=lambda r: abs(m[r][c]))
        m[c], m[p] = m[p], m[c]
        for r in range(c + 1, n):
            f = m[r][c] / m[c][c]
            for k in range(c, n + 1):
                m[r][k] -= f * m[c][k]
    x = [0.0] * n
    for r in range(n - 1, -1, -1):
        x[r] = (m[r][n] - sum(m[r][k] * x[k] for k in range(r + 1, n))) / m[r][r]
    return x


def _vec(feats: list[str], r: dict) -> list[float]:
    return [1.0] + [FEATURES[f]["fn"](r) for f in feats]


def fit(rows: list[dict], feats: list[str]) -> dict:
    xs = [_vec(feats, r) for r in rows]
    ys = [math.log(r["sale_price"]) for r in rows]
    k = len(xs[0])
    a = [[sum(x[i] * x[j] for x in xs) + (1e-3 if i == j else 0.0) for j in range(k)] for i in range(k)]
    b = [sum(x[i] * y for x, y in zip(xs, ys, strict=True)) for i in range(k)]
    return {"features": feats, "coef": _solve(a, b)}


def predict(model: dict, r: dict) -> float:
    return math.exp(sum(c * v for c, v in zip(model["coef"], _vec(model["features"], r), strict=True)))


def metrics(model: dict, rows: list[dict]) -> dict:
    errs = [abs(predict(model, r) - r["sale_price"]) / r["sale_price"] for r in rows]
    srt = sorted(errs)
    signed = sorted((predict(model, r) - r["sale_price"]) / r["sale_price"] for r in rows)
    return {"n": len(rows), "ppe10": round(100 * sum(e <= 0.10 for e in errs) / len(errs), 1),
            "mdape": round(100 * srt[len(srt) // 2], 1), "bias": round(100 * signed[len(signed) // 2], 1)}
