"""One forecast of growth for every port, learned from the test patches of all ships.

The log of the growth rate is a sum: a common level, water temperature, food in the water, the port itself,
the port in this season, and a habit of the ship's sensor. Each part starts as a normal guess, so each reading
updates all of them at once in closed form (Bayesian linear regression).
"""
import math
from dataclasses import dataclass, field

import numpy as np

from .model import Port, Reading

LEVEL, WARMTH, FOOD = math.log(5), 0.6, 0.3
SD_LEVEL, SD_WARMTH, SD_FOOD = 0.5, 0.3, 0.25
SD_PORT, SD_SEASON, SD_SHIP, SD_STAY = 0.6, 0.3, 0.15, 0.25
POINTS = {"sensor": 4.0, "diver": 5.0}  # how far a reading may be off, in percent of cover (one standard deviation)
ODD = 3.0


def rate(slime: float, days: float) -> float:
    """Growth rate in percent a day that leaves this much slime on a patch that was clean on arrival."""
    s = min(97.0, max(1.0, slime))
    return -100 / days * math.log(1 - s / 100)


def slime_after(start, k, days):
    return 100 - (100 - start) * np.exp(-k * days / 100)


def reading_sd(slime: float, source: str) -> float:
    """The same error in points matters more, in the log of the rate, when there is little to see."""
    s = min(97.0, max(1.0, slime))
    return POINTS[source] / ((100 - s) * -math.log(1 - s / 100))


@dataclass
class Forecast:
    mean: float
    sd: float


@dataclass
class Status:
    state: str
    why: str
    expected: float
    low: float
    high: float


@dataclass
class Ocean:
    ports: dict[str, Port]
    ships: list[str]
    prior_mean: np.ndarray
    prior_cov: np.ndarray
    mean: np.ndarray
    cov: np.ndarray
    status: dict[str, Status] = field(default_factory=dict)
    bad_sensors: set[str] = field(default_factory=set)

    def row(self, port: str, month: int, ship: str | None = None) -> np.ndarray:
        p, n = self.ports[port], len(self.ports)
        x = np.zeros(len(self.mean))
        at = list(self.ports).index(port)
        x[:3] = 1, (p.temperature(month) - 20) / 10, p.food
        x[3 + at] = 1
        x[3 + n + 4 * at + month % 12 // 3] = 1
        if ship is not None:
            x[3 + 5 * n + self.ships.index(ship)] = 1
        return x

    def forecast(self, port: str, month: int, ship: str | None = None) -> Forecast:
        x = self.row(port, month, ship)
        return Forecast(float(x @ self.mean), float(math.sqrt(x @ self.cov @ x)))

    def joint(self, stays: list[tuple[str, int]]) -> tuple[np.ndarray, np.ndarray]:
        """Means of several stays, and a square root of how they vary together, luck of each stay included."""
        x = np.array([self.row(p, m) for p, m in stays])
        return x @ self.mean, np.linalg.cholesky(x @ self.cov @ x.T + SD_STAY**2 * np.eye(len(stays)))

    def update(self, r: Reading) -> None:
        x = self.row(r.port, r.month, r.ship if r.source == "sensor" else None)
        noise = reading_sd(r.slime, r.source) ** 2 + SD_STAY**2
        gain = self.cov @ x / (x @ self.cov @ x + noise)
        self.mean = self.mean + gain * (math.log(rate(r.slime, r.days)) - x @ self.mean)
        self.cov = self.cov - np.outer(gain, x @ self.cov)

    def band(self, r: Reading, width: float) -> tuple[float, float, float]:
        """Slime expected on the patch, and the range that covers `width` standard deviations."""
        f = self.forecast(r.port, r.month, r.ship if r.source == "sensor" else None)
        spread = width * math.hypot(f.sd, SD_STAY)
        mid, low, high = (float(slime_after(0, math.exp(f.mean + z), r.days)) for z in (0, -spread, spread))
        blur = width * POINTS[r.source]
        return mid, max(0.0, mid - math.hypot(mid - low, blur)), min(100.0, mid + math.hypot(high - mid, blur))


def start(ports: list[Port], ships: list[str]) -> Ocean:
    n = len(ports)
    mean = np.zeros(3 + 5 * n + len(ships))
    mean[:3] = LEVEL, WARMTH, FOOD
    sd = np.concatenate([[SD_LEVEL, SD_WARMTH, SD_FOOD], np.full(n, SD_PORT), np.full(4 * n, SD_SEASON), np.full(len(ships), SD_SHIP)])
    cov = np.diag(sd**2)
    return Ocean({p.name: p for p in ports}, ships, mean, cov, mean, cov)


def learn(ports: list[Port], readings: list[Reading], believe: str = "") -> Ocean:
    """Uses the readings in turn. One far outside the forecast is held back until a diver has looked.

    `believe` names a reading to use without that check, to show what it would have done.
    """
    ocean = start(ports, sorted({r.ship for r in readings}))
    confirmed: set[str] = set()
    against: dict[str, str] = {}
    confirms: dict[str, str] = {}
    for d in (r for r in readings if r.source == "diver"):
        for s in (r for r in readings if r.source == "sensor" and (r.ship, r.port, r.month) == (d.ship, d.port, d.month)):
            if abs(s.slime - d.slime) > ODD * math.hypot(POINTS["sensor"], POINTS["diver"]):
                ocean.bad_sensors.add(s.ship)
                against[s.ship] = d.port
            else:
                confirmed.add(s.id)
                confirms[d.id] = s.id
    for r in readings:
        mid, low, high = ocean.band(r, 1.645)
        _, least, most = ocean.band(r, ODD)
        if r.source == "sensor" and r.ship in ocean.bad_sensors and r.id not in confirmed:
            state, why = "dropped", f"A diver in {against[r.ship]} found the sensor of {r.ship} wrong."
        elif r.id in confirms:
            state, why = "confirms", "It agrees with the sensor, so the stay counts once."
        elif not least <= r.slime <= most and r.id not in confirmed and r.source == "sensor" and r.id != believe:
            state = "held"
            why = f"Far outside the forecast of {low:.0f} to {high:.0f}%. Ask a diver before the fleet learns from it."
        else:
            state = "used"
            why = "A diver agrees." if r.id in confirmed else "Inside the forecast." if low <= r.slime <= high else "Outside the usual range, but possible."
            ocean.update(r)
        ocean.status[r.id] = Status(state, why, mid, low, high)
    return ocean
