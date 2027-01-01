"""200 made-up cases with a known answer, written before the search that is judged on them.

A case is the morning check history of one gauge plus the instruments that gauge tested. In two
kinds the gauge starts to read low (at once, or creeping); in the third the check piece itself
changes and no gauge does.
"""

from dataclasses import dataclass

import numpy as np

KINDS = ("jump", "creep", "check_piece_changed")
BASELINE_DAYS, PERIOD_DAYS = 128, 129
INSTRUMENTS = 1500
UNCERTAINTY = 0.02


@dataclass
class Case:
    kind: str
    # Readings of the check piece, % of nominal: this gauge minus the others, and the others alone.
    diff_base: np.ndarray
    diff: np.ndarray
    common_base: np.ndarray
    common: np.ndarray
    start: int  # first day of the period on which something was wrong
    low: float  # error found at calibration, % of reading, reads low
    test_day: np.ndarray
    true_error: np.ndarray  # % of range
    measured: np.ndarray
    limit: np.ndarray
    gauge_was_off: np.ndarray  # for each instrument, on the day it was tested


def make_case(kind: str, seed: int) -> Case:
    rng = np.random.default_rng(seed)
    total = BASELINE_DAYS + PERIOD_DAYS
    start = int(rng.integers(10, PERIOD_DAYS - 15))
    size = rng.uniform(0.08, 0.35)
    noise_sd = rng.uniform(0.03, 0.08)
    diff = rng.normal(0, noise_sd, total)
    common = rng.normal(0, noise_sd * 0.6, total)

    gauge_low = np.zeros(PERIOD_DAYS)
    if kind == "jump":
        gauge_low[start:] = size
    elif kind == "creep":
        gauge_low[start:] = size * np.arange(1, PERIOD_DAYS - start + 1) / (PERIOD_DAYS - start)
    else:
        shift = size * rng.choice([-1.0, 1.0])
        common[BASELINE_DAYS + start:] += shift
    diff[BASELINE_DAYS:] -= gauge_low

    limit = rng.choice([0.25, 0.5, 1.0], INSTRUMENTS, p=[0.25, 0.5, 0.25])
    test_day = rng.integers(0, PERIOD_DAYS, INSTRUMENTS)
    true_error = rng.normal(0, 0.45 * limit)
    measured = true_error + gauge_low[test_day] + rng.uniform(-0.015, 0.015, INSTRUMENTS)
    passed = np.abs(measured) <= limit  # only these left the plant
    return Case(
        kind, diff[:BASELINE_DAYS], diff[BASELINE_DAYS:], common[:BASELINE_DAYS], common[BASELINE_DAYS:],
        start, float(gauge_low.max()), test_day[passed], true_error[passed], measured[passed], limit[passed],
        gauge_low[test_day[passed]] > 0,
    )


def case_sets() -> tuple[list[Case], list[Case]]:
    """100 cases to set the search's limit on, and 100 others that are shown."""
    cases = [make_case(KINDS[i % 3], 9000 + i) for i in range(200)]
    return cases[:100], cases[100:]
