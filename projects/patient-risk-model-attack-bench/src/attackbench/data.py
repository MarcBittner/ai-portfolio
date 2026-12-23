"""Invented primary care patients. Nothing here is derived from real records."""

import numpy as np

# name, label, low, high, self_reported
FIELDS = [
    ("age", "Age", 40, 95, False),
    ("admissions_12m", "Hospital stays, last 12 months", 0, 6, False),
    ("er_visits_12m", "ER visits, last 12 months", 0, 8, False),
    ("chronic_conditions", "Chronic conditions", 0, 9, False),
    ("a1c", "Latest A1c", 4.5, 13.0, False),
    ("systolic_bp", "Systolic blood pressure", 95, 200, False),
    ("medications", "Active medications", 0, 18, False),
    ("missed_visits", "Missed appointments (self reported)", 0, 6, True),
    ("falls", "Falls (self reported)", 0, 4, True),
]
NAMES = [f[0] for f in FIELDS]
VERIFIED = [i for i, f in enumerate(FIELDS) if not f[4]]
SELF_REPORTED = [i for i, f in enumerate(FIELDS) if f[4]]
LOW = np.array([f[2] for f in FIELDS], dtype=float)
HIGH = np.array([f[3] for f in FIELDS], dtype=float)


def patients(n: int, seed: int) -> tuple[np.ndarray, np.ndarray]:
    rng = np.random.default_rng(seed)
    age = rng.normal(68, 11, n)
    admits = rng.poisson(0.5, n)
    er = rng.poisson(0.8, n) + admits // 2
    chronic = rng.poisson(2.2, n)
    a1c = rng.normal(6.6, 1.3, n)
    bp = rng.normal(136, 18, n)
    meds = rng.poisson(3, n) + chronic
    missed = rng.poisson(0.9, n)
    falls = rng.poisson(0.35, n)
    x = np.column_stack([age, admits, er, chronic, a1c, bp, meds, missed, falls]).astype(float)
    x = np.clip(x, LOW, HIGH)
    x = np.round(x, 1)
    z = (
        -3.4
        + 0.035 * (x[:, 0] - 68)
        + 0.75 * x[:, 1]
        + 0.3 * x[:, 2]
        + 0.28 * x[:, 3]
        + 0.2 * (x[:, 4] - 6.6)
        + 0.01 * (x[:, 5] - 136)
        + 0.03 * x[:, 6]
        + 0.35 * x[:, 7]
        + 0.55 * x[:, 8]
    )
    y = (rng.random(n) < 1 / (1 + np.exp(-z))).astype(int)
    return x, y
