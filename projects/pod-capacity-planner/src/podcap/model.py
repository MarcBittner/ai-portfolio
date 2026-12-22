"""Gray-box thermal model: inlet - supply = b0 + b1 * rack_kW + b2 * air_ratio^2, fitted per rack.

Bayesian linear regression with an engineering prior, so little data widens the error bar instead of
inventing a slope. Racks without a sensor borrow from sensored racks in the same position (row end or
mid-row) and carry the spread between those racks as extra uncertainty.
"""

from dataclasses import dataclass

import numpy as np

from . import plant

PRIOR_MEAN = np.array([1.5, 0.10, 5.0])
PRIOR_SD = np.array([1.0, 0.05, 3.0])
NOISE_SD = 0.3
MODEL_SD = 0.2


@dataclass
class ThermalModel:
    mean: np.ndarray
    cov: np.ndarray
    samples: dict
    rmse: float

    def inlets(self, state: plant.State) -> tuple[np.ndarray, np.ndarray]:
        loads = np.array(state.loads)
        ratio = plant.air_ratio(loads, state.fan, state.units)
        x = np.stack([np.ones(12), loads, np.full(12, ratio**2)], axis=1)
        temp = state.supply + (self.mean * x).sum(axis=1) + 9.0 * max(0.0, ratio - 1.0)
        var = np.einsum("ri,rij,rj->r", x, self.cov, x) + MODEL_SD**2
        return temp, np.sqrt(var)

    def upper(self, state: plant.State) -> np.ndarray:
        temp, sd = self.inlets(state)
        return temp + 2 * sd


def fit(rows: list[dict]) -> ThermalModel:
    loads = np.array([r["loads"] for r in rows])
    ratio = np.array([plant.air_ratio(r["loads"], r["fan"], (1, 1, 1)) for r in rows])
    supply = np.array([r["supply"] for r in rows])
    prior_prec = np.diag(1 / PRIOR_SD**2)
    mean = np.zeros((12, 3))
    cov = np.zeros((12, 3, 3))
    samples, errors = {}, []
    for name in plant.SENSORED:
        i = plant.RACKS.index(name)
        temps = np.array([np.nan if r["temps"][name] is None else r["temps"][name] for r in rows])
        ok = ~np.isnan(temps)
        x = np.stack([np.ones(ok.sum()), loads[ok, i], ratio[ok] ** 2], axis=1)
        y = temps[ok] - supply[ok]
        cov[i] = np.linalg.inv(prior_prec + x.T @ x / NOISE_SD**2)
        mean[i] = cov[i] @ (prior_prec @ PRIOR_MEAN + x.T @ y / NOISE_SD**2)
        samples[name] = int(ok.sum())
        errors.extend(y - x @ mean[i])
    for i, name in enumerate(plant.RACKS):
        if name in plant.SENSORED:
            continue
        peers = [plant.RACKS.index(s) for s in plant.SENSORED
                 if plant.IS_END[plant.RACKS.index(s)] == plant.IS_END[i]]
        mean[i] = mean[peers].mean(axis=0)
        spread = mean[peers].std(axis=0)
        cov[i] = cov[peers].mean(axis=0) + np.diag(np.maximum(spread, [0.2, 0.008, 0.4]) ** 2)
        samples[name] = 0
    return ThermalModel(mean, cov, samples, float(np.sqrt(np.mean(np.square(errors)))))
