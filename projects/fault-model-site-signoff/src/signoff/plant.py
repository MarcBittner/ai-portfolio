"""Invented etch chambers: one trace per wafer, from a fixed seed. Missing samples are NaN.

The seed was picked so that each of the four sites shows a different problem.
"""
from dataclasses import dataclass

import numpy as np
import pandas as pd

SAMPLES = 20
SENSORS = [  # name, unit, value in the main etch step, value the step before, wafer noise, sample noise
    ("RF reflected power", "W", 12.0, 0.0, 0.8, 0.9),
    ("Chamber pressure", "mTorr", 45.0, 30.0, 0.5, 0.6),
    ("Helium backside flow", "sccm", 8.0, 6.5, 0.3, 0.3),
    ("Etch gas flow", "sccm", 120.0, 100.0, 0.7, 0.8),
]
START = pd.Timestamp("2026-08-03")
WEEKS = 20
TRAIN_WEEKS = 12
LOTS_A_WEEK = 3
WAFERS = 25
BASELINE_LOTS = 2


@dataclass(frozen=True)
class Site:
    name: str
    makes: str
    link: str
    chambers: tuple[str, ...]
    first_week: int
    fault_weeks: tuple[int, ...]  # weeks with one faulty lot
    severity: float  # strength of a fault against the noise
    lot_spread: float
    limit_sigma: float  # where the limits running today sit
    false_stop_cost: int
    missed_wafer_cost: int
    gaps: float = 0.0
    in_notebook: bool = True  # False: the customer signed after the model was trained


SITES = [
    Site("Northfield", "300 mm logic", "Interface A, every sample arrives", ("NF-1", "NF-2"), 0,
         (0, 1, 2, 3, 5, 6, 7, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19), 1.55, 1.6, 5.0, 1800, 2600),
    Site("Kestrel Bay", "memory", "Interface A, every sample arrives", ("KB-1", "KB-2"), 0,
         (1, 3, 4, 6, 8, 10, 11, 13, 16, 18), 1.55, 1.6, 5.0, 2200, 1900),
    Site("Harrow Point", "power devices", "Interface A, every sample arrives", ("HP-1", "HP-2"), 0,
         (0, 2, 3, 5, 7, 8, 10, 12, 13, 14, 15, 16, 17, 19), 1.16, 1.6, 3.6, 900, 300),
    Site("Lindmoor", "MEMS, new customer", "Old SECS/GEM link, samples go missing", ("LM-1", "LM-2"), 11,
         (12, 13, 14, 15, 16, 17, 18, 19), 1.55, 1.6, 5.0, 700, 450, 0.4, False),
]


def _fault(trace: np.ndarray, mix: np.ndarray, phase: float, size: float) -> None:
    """Every faulty lot has its own mix of four causes, so two faults rarely look alike."""
    ramp = np.linspace(0, 1, SAMPLES)
    trace[0] += size * mix[0] * 2.6 * ramp  # RF match drifts
    trace[1] += size * mix[1] * 1.5 * np.sin(np.arange(SAMPLES) * 1.3 + phase)  # throttle valve sticks
    trace[2] += size * mix[2] * 1.1 * (ramp > 0.4)  # wafer lifts and helium leaks past it
    trace[3] += size * mix[3] * 2.4  # gas controller reads off


def build(seed: int = 46) -> tuple[pd.DataFrame, np.ndarray]:
    """Runs in time order within a site, and their traces as [run, sensor, sample]."""
    rng = np.random.default_rng(seed)
    base = np.array([s[2] for s in SENSORS])
    wafer_noise = np.array([s[4] for s in SENSORS])
    noise = np.array([s[5] for s in SENSORS])
    rows, traces = [], []
    for site in SITES:
        offsets = {c: rng.normal(0, 1.5, 4) * wafer_noise for c in site.chambers}
        number = 0
        for week in range(site.first_week, WEEKS):
            bad_lot = int(rng.integers(LOTS_A_WEEK)) if week in site.fault_weeks else None
            for k in range(LOTS_A_WEEK):
                number += 1
                lot = f"{site.chambers[0][:2]}{number:03d}"
                chamber = site.chambers[number % len(site.chambers)]
                lot_offset = rng.normal(0, site.lot_spread, 4) * wafer_noise
                mix = rng.normal(0, 1, 4)
                mix /= np.linalg.norm(mix)
                phase, size = rng.uniform(0, 3), site.severity * rng.uniform(0.7, 1.7)
                first = int(rng.integers(3, 14))
                last = first + int(rng.integers(5, 11))
                started = START + pd.Timedelta(weeks=week, days=2 * k, hours=int(rng.integers(6, 20)))
                for w in range(WAFERS):
                    level = base + offsets[chamber] + lot_offset + rng.normal(0, 0.5, 4) * wafer_noise
                    trace = level[:, None] + rng.normal(0, 1, (4, SAMPLES)) * noise[:, None]
                    fault = k == bad_lot and first <= w < last
                    if fault:
                        _fault(trace, mix, phase, size * rng.uniform(0.85, 1.15))
                    trace = np.round(trace, 2)
                    if rng.random() < site.gaps:
                        gap = int(rng.integers(1, 5))
                        # The old link is busy when the step starts, so most gaps are at the front.
                        at = 0 if rng.random() < 0.7 else int(rng.integers(1, SAMPLES - gap))
                        trace[:, at:at + gap] = np.nan
                    rows.append((f"{lot}-{w + 1:02d}", site.name, chamber, lot, week,
                                 started + pd.Timedelta(minutes=4 * w), fault))
                    traces.append(trace)
    runs = pd.DataFrame(rows, columns=["run", "site", "chamber", "lot", "week", "started", "fault"])
    return runs, np.array(traces)
