import math

import numpy as np
from scipy.stats import binomtest, norm


def bootstrap_ci(diff: np.ndarray, rounds: int = 4000, seed: int = 5) -> tuple[float, float]:
    """95% interval of the mean per-case difference; cases are resampled, so the pairing holds."""
    rng = np.random.default_rng(seed)
    means = diff[rng.integers(0, len(diff), (rounds, len(diff)))].mean(axis=1)
    low, high = np.percentile(means, [2.5, 97.5])
    return float(low), float(high)


def mcnemar(base_right: np.ndarray, new_right: np.ndarray) -> dict:
    fixed = int((~base_right & new_right).sum())
    broke = int((base_right & ~new_right).sum())
    n = fixed + broke
    p = float(binomtest(fixed, n, 0.5).pvalue) if n else 1.0
    return {"fixed": fixed, "broke": broke, "p": p}


def cases_needed(discordant_rate: float, gain: float = 0.02, power: float = 0.8) -> int:
    """Paired cases needed to detect `gain` in accuracy at a two-sided 5% level."""
    z = norm.ppf(0.975) + norm.ppf(power)
    return math.ceil(z * z * max(discordant_rate, gain) / gain**2)


def psi(expected: dict[str, float], actual: dict[str, float]) -> float:
    total = 0.0
    for key in set(expected) | set(actual):
        e = max(expected.get(key, 0.0), 1e-4)
        a = max(actual.get(key, 0.0), 1e-4)
        total += (a - e) * math.log(a / e)
    return total
