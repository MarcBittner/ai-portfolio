"""Plain-Python statistics so results are reproducible bit for bit."""

import math


def mean(xs: list[float]) -> float:
    return math.fsum(xs) / len(xs)


def var(xs: list[float]) -> float:
    m = mean(xs)
    return math.fsum((x - m) ** 2 for x in xs) / (len(xs) - 1)


def welch(a: list[float], b: list[float]) -> dict:
    """Difference in means (a - b) with a normal-approximation p-value; fine at n >= 30."""
    if len(a) < 30 or len(b) < 30:
        raise ValueError("each group needs at least 30 rows")
    se = math.sqrt(var(a) / len(a) + var(b) / len(b))
    diff = mean(a) - mean(b)
    z = diff / se
    return {"n_a": len(a), "n_b": len(b), "mean_a": round(mean(a), 2), "mean_b": round(mean(b), 2),
            "diff": round(diff, 2), "ci95": [round(diff - 1.96 * se, 2), round(diff + 1.96 * se, 2)],
            "p_value": round(math.erfc(abs(z) / math.sqrt(2)), 4), "method": "welch, normal approximation"}


def ols(xs: list[float], ys: list[float]) -> dict:
    mx, my = mean(xs), mean(ys)
    sxx = math.fsum((x - mx) ** 2 for x in xs)
    if sxx == 0:
        raise ValueError("x has no variance")
    slope = math.fsum((x - mx) * (y - my) for x, y in zip(xs, ys, strict=True)) / sxx
    ss_tot = math.fsum((y - my) ** 2 for y in ys)
    ss_res = math.fsum((y - (my + slope * (x - mx))) ** 2 for x, y in zip(xs, ys, strict=True))
    return {"n": len(xs), "slope": round(slope, 3), "intercept": round(my - slope * mx, 2),
            "r2": round(1 - ss_res / ss_tot, 3) if ss_tot else 0.0}
