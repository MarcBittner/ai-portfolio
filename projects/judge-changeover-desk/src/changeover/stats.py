"""The few statistics the desk needs, small enough to check by hand."""
from dataclasses import dataclass
from math import sqrt

# Two-sided 95% points of Student's t for 1 to 30 degrees of freedom.
T95 = [12.706, 4.303, 3.182, 2.776, 2.571, 2.447, 2.365, 2.306, 2.262, 2.228, 2.201, 2.179, 2.160, 2.145, 2.131,
       2.120, 2.110, 2.101, 2.093, 2.086, 2.080, 2.074, 2.069, 2.064, 2.060, 2.056, 2.052, 2.048, 2.045, 2.042]


def t95(df: int) -> float:
    if df <= 30:
        return T95[df - 1]
    return next(t for limit, t in ((40, 2.042), (60, 2.021), (120, 2.000), (float("inf"), 1.980)) if df < limit)


@dataclass(frozen=True)
class Interval:
    mean: float
    half: float
    n: int
    sd: float

    @property
    def low(self) -> float:
        return self.mean - self.half

    @property
    def high(self) -> float:
        return self.mean + self.half

    def view(self) -> dict:
        return {"mean": round(self.mean, 1), "low": round(self.low, 1), "high": round(self.high, 1), "n": self.n}


def interval(values: list[float]) -> Interval | None:
    n = len(values)
    if n < 2:
        return None
    mean = sum(values) / n
    sd = sqrt(sum((v - mean) ** 2 for v in values) / (n - 1))
    return Interval(mean, t95(n - 1) * sd / sqrt(n), n, sd)


def line(points: list[tuple[float, float]]) -> tuple[float, float]:
    """Least squares y = a + b*x. With no spread in x the best guess is the mean of y."""
    n = len(points)
    mx, my = sum(x for x, _ in points) / n, sum(y for _, y in points) / n
    sxx = sum((x - mx) ** 2 for x, _ in points)
    b = sum((x - mx) * (y - my) for x, y in points) / sxx if sxx > 1e-9 else 0.0
    return my - b * mx, b
