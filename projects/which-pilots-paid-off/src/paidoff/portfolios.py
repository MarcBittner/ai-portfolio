"""300 made-up portfolios of twelve pilots whose true effects are known.

Written before the chooser and not tuned afterwards. The true effects, the money each idea can move
and the noise are all drawn here; the ways of choosing see only the weekly rows.
"""

from dataclasses import dataclass

import numpy as np

SEED = 20270101
PER_LEVEL = 100
IDEAS, WITH, WITHOUT, WEEKS = 12, 4, 8, 12
# Spread of one site's own change, and of one week around it, in percent of the baseline.
NOISE = {"quiet": (2.0, 3.0), "middling": (5.0, 7.0), "noisy": (10.0, 14.0)}


@dataclass
class Portfolio:
    level: str
    true_effect: np.ndarray  # percent of baseline, one per idea
    money_per_percent: np.ndarray  # dollars a year for one percent
    cost: np.ndarray  # running cost, dollars a year
    rows: np.ndarray  # idea, site, week

    def true_value(self) -> np.ndarray:
        return self.true_effect * self.money_per_percent - self.cost


def generate() -> list[Portfolio]:
    rng = np.random.default_rng(SEED)
    sites, out = WITH + WITHOUT, []
    for level, (site_sd, week_sd) in NOISE.items():
        for _ in range(PER_LEVEL):
            effect = rng.normal(6.0, 8.0, IDEAS)
            scale = np.exp(rng.normal(np.log(60_000), 0.7, IDEAS))
            cost = rng.uniform(80_000, 350_000, IDEAS)
            # Everything gets better (or worse) over the trial, with or without the pilot.
            trend = rng.normal(4.0, 3.0, IDEAS)
            level_of_site = rng.normal(100.0, 8.0, (IDEAS, sites, 1))
            own_change = rng.normal(0.0, site_sd, (IDEAS, sites))
            rows = level_of_site + rng.normal(0.0, week_sd, (IDEAS, sites, 2 * WEEKS))
            after = trend[:, None] + own_change
            after[:, :WITH] += effect[:, None]
            rows[:, :, WEEKS:] += after[:, :, None]
            out.append(Portfolio(level, effect, scale, cost, rows))
    return out
