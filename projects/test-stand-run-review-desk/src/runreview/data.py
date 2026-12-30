"""Made-up test-stand runs. Seeded, so every visitor and every test sees the same numbers."""

from functools import cache

import numpy as np

RATE_HZ = 10
SECONDS = 600
HOLD = (200, 500)
VIB_RATE_HZ = 5120
VIB_N = 4096
SHAFT_HZ = 500.0
VIB_TIMES = tuple(range(20, SECONDS, 20))

CHANNELS = {
    "tit_c": {"label": "Turbine inlet temperature", "unit": "°C", "lo": None, "hi": 720.0, "drift": 8.0, "noise": 1.2},
    "tip_bar": {"label": "Turbine inlet pressure", "unit": "bar", "lo": None, "hi": 255.0, "drift": 4.0, "noise": 0.6},
    "cit_c": {"label": "Compressor inlet temperature", "unit": "°C", "lo": 32.0, "hi": 40.0, "drift": 1.5, "noise": 0.15},
    "speed_rpm": {"label": "Shaft speed", "unit": "rpm", "lo": None, "hi": 30900.0, "drift": 150.0, "noise": 20.0},
}
PLATEAU = {"tit_c": (300.0, 700.0), "tip_bar": (90.0, 240.0), "cit_c": (35.0, 35.5), "speed_rpm": (6000.0, 30000.0)}

RUNS = {
    "R-101": {"unit": "TA-001", "title": "Reference hot run", "date": "made-up day 1", "seed": 101, "reference": True},
    "R-102": {"unit": "TA-002", "title": "Full-speed hold", "date": "made-up day 4", "seed": 102},
    "R-103": {"unit": "TA-003", "title": "Thermal soak", "date": "made-up day 6", "seed": 103},
    "R-104": {"unit": "TA-004", "title": "Acceptance run", "date": "made-up day 8", "seed": 104},
}
REFERENCE_RUN = "R-101"


def _profile(t, lo, hi):
    return lo + (hi - lo) * np.clip(np.minimum((t - 20) / 160, (590 - t) / 70), 0, 1)


@cache
def channels(run_id):
    """Time axis in seconds and one array per channel; NaN is a lost sample."""
    rng = np.random.default_rng(RUNS[run_id]["seed"])
    t = np.arange(SECONDS * RATE_HZ) / RATE_HZ
    out = {k: _profile(t, *PLATEAU[k]) + rng.normal(0, c["noise"], t.size) for k, c in CHANNELS.items()}
    if run_id == "R-102":
        out["speed_rpm"] += np.where((t > 402) & (t < 409), 1100.0, 0.0)
    if run_id == "R-103":
        out["tit_c"] += np.clip((t - 260) / 200, 0, 1) * 26.0
        out["tip_bar"][(t >= 330) & (t < 341)] = np.nan
    return t, out


@cache
def vibration(run_id):
    """Bearing accelerometer bursts in g, one row per time in VIB_TIMES."""
    rng = np.random.default_rng(RUNS[run_id]["seed"] + 1000)
    n = np.arange(VIB_N) / VIB_RATE_HZ
    bursts = []
    for at in VIB_TIMES:
        level = float(_profile(np.array(float(at)), 0.0, 1.0))
        f = SHAFT_HZ * (0.2 + 0.8 * level)
        one = 0.4 * level
        two = 0.12 * level
        sub = 0.0
        if run_id == "R-102" and at >= 300:
            sub = 0.75 * level * min(1.0, (at - 280) / 120)
            one *= 1.5
        x = (one * np.sin(2 * np.pi * f * n) + two * np.sin(2 * np.pi * 2 * f * n)
             + sub * np.sin(2 * np.pi * 0.43 * f * n) + rng.normal(0, 0.04, VIB_N))
        bursts.append(x)
    return np.array(bursts), np.array([SHAFT_HZ * (0.2 + 0.8 * float(_profile(np.array(float(a)), 0.0, 1.0))) for a in VIB_TIMES])
