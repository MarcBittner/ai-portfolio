"""Synthetic growth-funnel data with a known causal graph, so every model can be scored against the truth."""
import numpy as np

COLS = ["spend", "posts", "reach", "engagement", "signups"]
TIER = {"spend": 0, "posts": 0, "reach": 1, "engagement": 2, "signups": 3}
SCALE = {"spend": (50.0, 10.0), "posts": (40.0, 8.0), "reach": (200.0, 40.0), "engagement": (30.0, 6.0), "signups": (120.0, 25.0)}
LIMITS = {"spend": (0, 150), "posts": (0, 120), "reach": (0, 500), "engagement": (0, 100), "signups": (0, 400)}

# parent -> child coefficients in standardised units
REGIMES = {
    "a": {"reach": {"spend": 0.8, "posts": 0.6}, "engagement": {"reach": 0.7}, "signups": {"engagement": 0.6}},
    "b": {"reach": {"spend": 0.8}, "engagement": {"reach": 0.6, "posts": 0.7}, "signups": {"engagement": 0.5, "spend": 0.5}},
}
BATCHES = {
    "regime_a": {"regime": "a", "n": 365, "seed": 11, "blurb": "A year of daily data under the original platform behaviour."},
    "regime_b": {"regime": "b", "n": 365, "seed": 12, "blurb": "The platform changed its ranking: creator posts now drive engagement directly, and spend also converts directly."},
    "bad_units": {"regime": "a", "n": 365, "seed": 13, "bad": "units", "blurb": "Spend arrives in cents instead of dollars and 12% of posts are missing (an upstream export bug)."},
    "tiny": {"regime": "a", "n": 60, "seed": 14, "blurb": "Only 60 days of data: clean, but too little to trust a graph."},
}


def truth_edges(regime: str) -> set[tuple[str, str]]:
    return {(p, c) for c, ps in REGIMES[regime].items() for p in ps}


def generate(regime: str, n: int, seed: int) -> dict[str, np.ndarray]:
    rng = np.random.default_rng(seed)
    z: dict[str, np.ndarray] = {}
    for c in ("spend", "posts"):
        e = rng.normal(size=n)
        x = np.zeros(n)
        for t in range(1, n):
            x[t] = 0.4 * x[t - 1] + e[t] * 0.92
        z[c] = x
    for c in ("reach", "engagement", "signups"):
        z[c] = sum(w * z[p] for p, w in REGIMES[regime][c].items()) + rng.normal(size=n) * 0.8
    return {c: SCALE[c][0] + SCALE[c][1] * z[c] for c in COLS}


def make(batch: str) -> dict[str, np.ndarray]:
    b = BATCHES[batch]
    d = generate(b["regime"], b["n"], b["seed"])
    if b.get("bad") == "units":
        d["spend"] = d["spend"] * 100
        rng = np.random.default_rng(b["seed"] + 1)
        d["posts"] = np.where(rng.random(b["n"]) < 0.12, np.nan, d["posts"])
    return d


def true_effect(regime: str, treat: str, outcome: str) -> float:
    """Total effect of one raw unit of `treat` on `outcome` implied by the generating graph."""
    idx = {c: i for i, c in enumerate(COLS)}
    b = np.zeros((5, 5))
    for c, ps in REGIMES[regime].items():
        for p, w in ps.items():
            b[idx[c], idx[p]] = w
    t = np.linalg.inv(np.eye(5) - b)
    return float(t[idx[outcome], idx[treat]] * SCALE[outcome][1] / SCALE[treat][1])
