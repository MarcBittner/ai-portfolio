"""Per-SKU baseline learned from a golden reference population: median and robust spread."""

from __future__ import annotations

import statistics
from typing import Any

K = 4.0
MIN_REL_SIGMA = 0.004
FLAKY_CV = 0.02
LOWER_ONLY = ("tflops", "mem_bw", "pcie")
UPPER_ONLY = ("peak_temp", "ecc_corr")
TWO_SIDED = ("power",)
METRICS = LOWER_ONLY + UPPER_ONLY + TWO_SIDED
UNITS = {"tflops": "TFLOPS", "mem_bw": "GB/s", "pcie": "GB/s", "peak_temp": "C", "ecc_corr": "/h", "power": "W"}


def _mad_sigma(vals: list[float]) -> float:
    m = statistics.median(vals)
    return 1.4826 * statistics.median(abs(v - m) for v in vals)


def learn(golden: list[dict[str, Any]]) -> dict[str, Any]:
    fws = {g["fw"] for g in golden}
    assert len(fws) == 1, "golden population must share one firmware"
    metrics = {}
    for name in METRICS:
        vals = [float(g[name]) for g in golden]
        med = statistics.median(vals)
        sigma = max(_mad_sigma(vals), MIN_REL_SIGMA * med, 0.5)
        lo = med - K * sigma if name not in UPPER_ONLY else None
        hi = med + K * sigma if name not in LOWER_ONLY else None
        metrics[name] = {"median": round(med, 2), "sigma": round(sigma, 3),
                         "lo": None if lo is None else round(lo, 2),
                         "hi": None if hi is None else round(hi, 2), "unit": UNITS[name]}
    return {"n": len(golden), "fw": fws.pop(), "k": K, "flaky_cv": FLAKY_CV, "metrics": metrics}


def cv(runs: list[float]) -> float:
    return statistics.pstdev(runs) / statistics.fmean(runs)
