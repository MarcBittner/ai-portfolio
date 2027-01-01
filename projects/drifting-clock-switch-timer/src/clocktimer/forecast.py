"""A straight line through what has been read since the clock was lost, with a band around it.

It sees only readings up to the minute it is made at.
"""

import math
from dataclasses import dataclass

from .sim import ASSUMPTIONS, seconds

LOSS = float(seconds(ASSUMPTIONS["evening"]["loss"]))


@dataclass(frozen=True)
class Forecast:
    made_at: float
    sign: int  # +1: the clock runs slow, -1: fast
    size_ms: float  # size of the error at made_at
    margin_ms: float
    rate_low: float  # ms per second
    rate_high: float
    allowance: float  # ms per second per second

    def band(self, t: float) -> tuple[float, float]:
        """Lowest and highest size of the error expected at time t."""
        dt = t - self.made_at
        bend = self.allowance * dt * dt / 2
        low = self.size_ms - self.margin_ms + self.rate_low * dt - bend
        high = self.size_ms + self.margin_ms + self.rate_high * dt + bend
        return max(0.0, low), high

    def _reaches(self, limit: float, high: bool) -> float | None:
        for step in range(0, 4 * 3600):
            if self.band(self.made_at + step)[high] >= limit:
                return self.made_at + step
        return None

    def early_edge(self, limit_ms: float) -> float | None:
        return self._reaches(limit_ms, True)

    def late_edge(self, limit_ms: float) -> float | None:
        return self._reaches(limit_ms, False)


def forecast(readings: list[tuple[float, float]], now: float, since: float = LOSS) -> Forecast:
    half = ASSUMPTIONS["forecast"]["reading_s"] / 2
    # A reading is a mean over the seconds before it, so it belongs to the middle of them.
    points = [(t - half, e) for t, e in readings if since + half < t <= now]
    if len(points) < 3:
        raise ValueError("too few readings for a forecast")
    count = len(points)
    mean_t = sum(t for t, _ in points) / count
    mean_e = sum(e for _, e in points) / count
    spread = sum((t - mean_t) ** 2 for t, _ in points)
    slope = sum((t - mean_t) * (e - mean_e) for t, e in points) / spread
    sign = 1 if slope >= 0 else -1
    level = mean_e + slope * (now - mean_t)
    noise = math.sqrt(sum((e - mean_e - slope * (t - mean_t)) ** 2 for t, e in points) / (count - 2))
    allowance = ASSUMPTIONS["forecast"]["rate_change_ppm_per_min"] / 60 / 1000
    # The slope is the mean over the readings; the rate today may already differ by half a window of change.
    lag = allowance * (now - since) / 2
    rate = sign * slope
    return Forecast(
        made_at=now, sign=sign, size_ms=abs(level),
        margin_ms=3 * noise + 0.05,  # the floor covers the bend a straight line misses
        rate_low=max(0.0, rate - lag), rate_high=rate + lag, allowance=allowance,
    )

