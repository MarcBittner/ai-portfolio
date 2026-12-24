"""How many clicks a position gives, read from the site's own non-branded searches.

Thin data is pulled towards a starting curve, so one lucky row cannot bend it.
"""
from .export import Row

START = [0.28, 0.15, 0.10, 0.072, 0.053, 0.041, 0.032, 0.026, 0.022, 0.019,
         0.011, 0.010, 0.009, 0.008, 0.007, 0.006, 0.006, 0.005, 0.005, 0.005]
BEYOND = 0.002
START_VIEWS = 5000
AI_START = {"none": 1.0, "others": 0.55, "us": 0.80}
AI_START_CLICKS = 200


def at(curve: list[float], position: float) -> float:
    if position <= 1:
        return curve[0]
    if position >= len(curve):
        return BEYOND if position > len(curve) else curve[-1]
    low = int(position)
    share = position - low
    return curve[low - 1] * (1 - share) + curve[low] * share


class Curve:
    def __init__(self, rows: list[Row]):
        rows = [r for r in rows if not r.brand]
        clicks, views = [0.0] * len(START), [0.0] * len(START)
        for r in rows:
            p = round(r.position)
            if r.ai == "none" and p <= len(START):
                clicks[p - 1] += r.clicks
                views[p - 1] += r.impressions
        self.points: list[float] = []
        for i, start in enumerate(START):
            rate = (clicks[i] + START_VIEWS * start) / (views[i] + START_VIEWS)
            self.points.append(min(rate, self.points[-1]) if self.points else rate)
        self.ai = {"none": 1.0}
        for cited in ("others", "us"):
            seen = sum(r.clicks for r in rows if r.ai == cited)
            normal = sum(r.impressions * at(self.points, r.position) for r in rows if r.ai == cited)
            self.ai[cited] = min(1.0, (seen + AI_START_CLICKS * AI_START[cited]) / (normal + AI_START_CLICKS))

    def rate(self, position: float, ai: str = "none") -> float:
        return at(self.points, position) * self.ai[ai]
