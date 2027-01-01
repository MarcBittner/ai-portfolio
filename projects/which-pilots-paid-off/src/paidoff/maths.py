"""What a pilot itself did: the change at its sites less the change at the sites without it."""

from dataclasses import dataclass

import numpy as np

# Two-sided 95 % points of Student's t, degrees of freedom 1 to 20.
_T = [12.706, 4.303, 3.182, 2.776, 2.571, 2.447, 2.365, 2.306, 2.262, 2.228,
      2.201, 2.179, 2.160, 2.145, 2.131, 2.120, 2.110, 2.101, 2.093, 2.086]


def t975(df: float) -> float:
    return float(np.interp(df, range(1, len(_T) + 1), _T))


def _difference(a: np.ndarray, b: np.ndarray) -> tuple[float, float, float]:
    """Difference of two group means, its standard error and Welch's degrees of freedom."""
    va, vb = a.var(ddof=1) / len(a), b.var(ddof=1) / len(b)
    se = float(np.sqrt(va + vb))
    df = (va + vb) ** 2 / (va**2 / (len(a) - 1) + vb**2 / (len(b) - 1)) if se else len(a) + len(b) - 2
    return float(a.mean() - b.mean()), se, float(df)


@dataclass
class Measured:
    base: float  # mean of the pilot sites in the 12 weeks before
    effect: float  # improvement in the measure's own unit, positive is better
    se: float
    df: float
    low: float
    high: float
    before_after: float  # improvement at the pilot sites alone
    without: float  # improvement at the sites without the pilot
    can_tell: bool
    drift_with: float  # improvement per week before the pilot, pilot sites
    drift_without: float


def measure(rows: np.ndarray, with_sites: int, better: str) -> Measured:
    """`rows` is site by week, pilot sites first, the first half of the weeks before the pilot."""
    sign = -1.0 if better == "lower" else 1.0
    weeks = rows.shape[1] // 2
    # One figure per site: weeks of one site hang together and are not independent proofs.
    change = sign * (rows[:, weeks:].mean(axis=1) - rows[:, :weeks].mean(axis=1))
    a, b = change[:with_sites], change[with_sites:]
    effect, se, df = _difference(a, b)

    t = np.arange(weeks) - (weeks - 1) / 2
    slope = sign * (rows[:, :weeks] @ t) / (t @ t)
    apart, apart_se, apart_df = _difference(slope[:with_sites], slope[with_sites:])
    half = t975(df) * se
    return Measured(
        base=float(rows[:with_sites, :weeks].mean()), effect=effect, se=se, df=df,
        low=effect - half, high=effect + half, before_after=float(a.mean()), without=float(b.mean()),
        can_tell=abs(apart) <= t975(apart_df) * apart_se,
        drift_with=float(slope[:with_sites].mean()), drift_without=float(slope[with_sites:].mean()),
    )
