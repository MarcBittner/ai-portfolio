from __future__ import annotations

import numpy as np

from shopline import config

FLAG_FRACTION = 0.20


def idx(features: list[str]) -> list[int]:
    return [config.FEATURES.index(f) for f in features]


def auc(y: np.ndarray, s: np.ndarray) -> float:
    pos, neg = s[y == 1], s[y == 0]
    if len(pos) == 0 or len(neg) == 0:
        return float("nan")
    order = np.argsort(np.concatenate([pos, neg]), kind="mergesort")
    vals = np.concatenate([pos, neg])[order]
    ranks = np.empty(len(vals))
    i = 0
    while i < len(vals):
        j = i
        while j + 1 < len(vals) and vals[j + 1] == vals[i]:
            j += 1
        ranks[i:j + 1] = (i + j) / 2.0 + 1.0
        i = j + 1
    r = np.empty(len(vals))
    r[order] = ranks
    return float((r[: len(pos)].sum() - len(pos) * (len(pos) + 1) / 2.0) / (len(pos) * len(neg)))


def bootstrap_auc(y: np.ndarray, s: np.ndarray, n: int = 200, seed: int = 7) -> tuple[float, float]:
    rng = np.random.default_rng(seed)
    out = []
    for _ in range(n):
        ix = rng.integers(0, len(y), len(y))
        a = auc(y[ix], s[ix])
        if a == a:
            out.append(a)
    return float(np.percentile(out, 2.5)), float(np.percentile(out, 97.5))


def threshold_for_fraction(s: np.ndarray, frac: float = FLAG_FRACTION) -> float:
    k = max(1, int(round(len(s) * frac)))
    return float(np.sort(s)[::-1][k - 1])


def flagged_metrics(y: np.ndarray, s: np.ndarray, thr: float) -> dict:
    flag = s >= thr
    tp = int((flag & (y == 1)).sum())
    return {
        "flagged": int(flag.sum()), "tp": tp,
        "recall": tp / max(1, int((y == 1).sum())),
        "precision": tp / max(1, int(flag.sum())),
    }


def rules_score(X: np.ndarray) -> np.ndarray:
    f = {name: X[:, i] for i, name in enumerate(config.FEATURES)}
    return (
        f["gas_dip_frac"] / 0.08
        + np.clip(0.75 - f["heat_kj_mm"], 0, None) / 0.2
        + np.clip(f["heat_kj_mm"] - 1.6, 0, None) / 0.3
    )


class Logit:
    def __init__(self, features: list[str], l2: float = 1.0):
        self.features, self.l2 = features, l2
        self.mu = self.sd = self.w = None
        self.b = 0.0

    def fit(self, X: np.ndarray, y: np.ndarray) -> Logit:
        Z = self._z(X[:, idx(self.features)], fit=True)
        n, d = Z.shape
        A = np.hstack([np.ones((n, 1)), Z])
        beta = np.zeros(d + 1)
        reg = np.eye(d + 1) * self.l2
        reg[0, 0] = 0.0
        for _ in range(40):
            p = 1.0 / (1.0 + np.exp(-np.clip(A @ beta, -30, 30)))
            g = A.T @ (p - y) + reg @ beta
            H = (A.T * (p * (1 - p))) @ A + reg + np.eye(d + 1) * 1e-9
            step = np.linalg.solve(H, g)
            beta -= step
            if np.abs(step).max() < 1e-8:
                break
        self.b, self.w = float(beta[0]), beta[1:]
        return self

    def _z(self, Xs: np.ndarray, fit: bool = False) -> np.ndarray:
        if fit:
            self.mu, self.sd = Xs.mean(0), Xs.std(0) + 1e-9
        return (Xs - self.mu) / self.sd

    def predict(self, X: np.ndarray) -> np.ndarray:
        z = self._z(X[:, idx(self.features)])
        return 1.0 / (1.0 + np.exp(-np.clip(self.b + z @ self.w, -30, 30)))

    def contributions(self, x: np.ndarray) -> list[dict]:
        z = self._z(x[None, idx(self.features)])[0]
        return sorted(
            ({"feature": f, "value": float(x[config.FEATURES.index(f)]), "effect": float(w * zz)}
             for f, w, zz in zip(self.features, self.w, z, strict=True)),
            key=lambda c: -abs(c["effect"]),
        )

    def to_json(self) -> dict:
        return {"features": self.features, "l2": self.l2, "mu": self.mu.tolist(),
                "sd": self.sd.tolist(), "w": self.w.tolist(), "b": self.b}

    @staticmethod
    def from_json(d: dict) -> Logit:
        m = Logit(d["features"], d["l2"])
        m.mu, m.sd, m.w, m.b = np.array(d["mu"]), np.array(d["sd"]), np.array(d["w"]), d["b"]
        return m


def behaviour_tests(predict, X: np.ndarray, y: np.ndarray, thr: float) -> list[dict]:
    gi, hi, gm = (config.FEATURES.index(n) for n in ("gas_dip_frac", "heat_kj_mm", "gas_mean"))
    out = []
    base = predict(X)

    X1 = X.copy()
    X1[:, gm] = X1[:, gm] + X1[:, gi] * 6.0
    X1[:, gi] = 0.0
    after = predict(X1)
    up = float(np.mean(after > base + 1e-9))
    out.append({
        "name": "Removing gas dips never raises risk",
        "detail": f"risk rose on {up * 100:.1f}% of test welds (limit 5%); mean risk {base.mean():.3f} to {after.mean():.3f}",
        "passed": up <= 0.05 and after.mean() <= base.mean(),
    })

    rng = np.random.default_rng(3)
    Xn = X * (1.0 + rng.normal(0, 0.005, X.shape))
    d = float(np.mean(np.abs(predict(Xn) - base)))
    out.append({
        "name": "Half-percent sensor noise barely moves the score",
        "detail": f"mean absolute change {d:.4f} (limit 0.02)", "passed": d <= 0.02,
    })

    bad = np.median(X[y == 0], axis=0)[None, :].copy()
    bad[0, gi], bad[0, gm] = 0.38, bad[0, gm] - 0.38 * 6.0
    s_bad = float(predict(bad)[0])
    out.append({
        "name": "A weld with 38% of its arc time under 10 L/min is flagged",
        "detail": f"score {s_bad:.3f} against the flag cut-off {thr:.3f}", "passed": s_bad >= thr,
    })

    good = np.median(X[y == 0], axis=0)[None, :]
    s_good = float(predict(good)[0])
    out.append({
        "name": "A typical passing weld is not flagged",
        "detail": f"score {s_good:.3f} against the flag cut-off {thr:.3f}", "passed": s_good < thr,
    })

    vs = config.FEATURES.index("volts_step")
    shaky = np.median(X[y == 0], axis=0)[None, :].copy()
    shaky[0, vs] = shaky[0, vs] * 3.0
    s_shaky = float(predict(shaky)[0])
    out.append({
        "name": "A weld with three times the arc-voltage jitter scores above a typical one",
        "detail": f"score {s_shaky:.3f} against typical {s_good:.3f}", "passed": s_shaky > s_good,
    })
    return out
