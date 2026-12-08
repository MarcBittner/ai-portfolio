"""Seeded synthetic casualty vitals. No real patient data."""
from __future__ import annotations

import random

SAMPLE_S = 15
KINDS = ("stable", "hemorrhage", "compensated")


def trajectory(seed: int, kind: str, seconds: int = 3600, onset: int | None = None,
               slope: float = 1.0) -> tuple[list[dict], int | None]:
    """Vitals every 15 s. Returns (readings, onset_ts); onset is None for stable casualties."""
    if kind not in KINDS:
        raise ValueError(kind)
    rng = random.Random(f"{seed}:{kind}")
    n = seconds // SAMPLE_S
    if kind == "stable":
        onset = None
    elif onset is None:
        onset = rng.randrange(600, max(601, seconds - 900), SAMPLE_S)
    k0 = None if onset is None else onset // SAMPLE_S
    artefact = 0
    out = []
    for i in range(n):
        hr = 80 + rng.gauss(0, 3)
        sbp = 120 + rng.gauss(0, 4)
        spo2 = 98 + rng.gauss(0, 0.7)
        rr = 16 + rng.gauss(0, 1)
        if k0 is not None and i >= k0:
            k = i - k0
            if kind == "hemorrhage":
                hr += min(70, 1.2 * slope * k)
                sbp -= min(60, 1.5 * slope * k)
                spo2 -= min(9, 0.05 * k)
                rr += min(14, 0.15 * k)
            else:
                hr += min(16, 0.5 * k)
                sbp -= min(8, 0.2 * k)
        if artefact == 0 and rng.random() < 0.006:
            artefact = 1 if rng.random() < 0.8 else 2
        if artefact:
            hr += 45
            sbp -= 20
            spo2 -= 6
            artefact -= 1
        out.append({"ts": i * SAMPLE_S, "hr": round(hr), "sbp": round(sbp), "spo2": min(100, round(spo2)),
                    "rr": round(rr), "temp": round(36.8 + rng.gauss(0, 0.1), 1)})
    return out, onset
