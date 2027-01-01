import math


def interval(diff: float, var: float, tau: float, alpha: float) -> tuple[float, float]:
    """Always-valid interval from the mixture sequential probability ratio test with a normal mixture.

    It covers the true difference at every look at once with probability about 1 - alpha,
    so it may be read every day. `tau` has to be fixed before the data is seen.
    """
    t2 = tau * tau
    radius = math.sqrt(2 * var * (var + t2) / t2 * (math.log(1 / alpha) + 0.5 * math.log((var + t2) / var)))
    return diff - radius, diff + radius


def proportion(x: int, n: int) -> tuple[float, float]:
    """Rate and the variance of that rate; the half-count keeps the variance above zero."""
    if n == 0:
        return 0.0, 0.25
    smoothed = (x + 0.5) / (n + 1)
    return x / n, smoothed * (1 - smoothed) / n


def per_start(users: int, starts: int, crashes: int, ss: int, cc: int, sc: int) -> tuple[float, float]:
    """Crashes per app start. One user's starts are not independent, so the user is the unit (delta method)."""
    if users < 2 or starts == 0:
        return 0.0, 0.25
    rate = crashes / starts
    residual = max(cc - 2 * rate * sc + rate * rate * ss, 0.5)
    return rate, residual * users / (users - 1) / (starts * starts)
