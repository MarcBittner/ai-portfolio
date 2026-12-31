"""Annual loss by Monte Carlo, with the Open FAIR factors.

The random draws are made once from a fixed seed; a plan only changes the multipliers, so two plans are
compared on the same 10,000 simulated years and every difference comes from the plan."""
import numpy as np

from .data import RISKS

RUNS = 10_000
SEED = 20261231
MAX_EVENTS = 30


def pert(rng, lo, mode, hi, size):
    a = 1 + 4 * (mode - lo) / (hi - lo)
    return lo + (hi - lo) * rng.beta(a, 6 - a, size)


def pert_mean(r):
    return (r[0] + 4 * r[1] + r[2]) / 6


def _draw(i, risk):
    rng = np.random.default_rng([SEED, i])
    tef = pert(rng, *risk["tef"], RUNS)
    vuln = pert(rng, *risk["vuln"], RUNS)
    slef = pert(rng, *risk["slef"], RUNS)
    u = rng.random(RUNS)
    shape = (RUNS, MAX_EVENTS)
    primary = pert(rng, *risk["primary"], shape)
    secondary = pert(rng, *risk["secondary"], shape) * (rng.random(shape) < slef[:, None])
    total = np.zeros((RUNS, MAX_EVENTS + 1), dtype=np.float32)
    total[:, 1:] = np.cumsum(primary + secondary, axis=1)
    return tef * vuln, u, total


DRAWS = {r["id"]: _draw(i, r) for i, r in enumerate(RISKS)}


def poisson_from_uniform(u, lam):
    """Inverse CDF, so that a lower rate never gives more events in the same simulated year."""
    term = np.exp(-lam)
    cdf = term.copy()
    n = np.zeros(len(u), dtype=np.int64)
    for k in range(1, MAX_EVENTS + 1):
        more = u > cdf
        if not more.any():
            break
        n += more
        term = term * lam / k
        cdf += term
    return n


def losses(risk_id, vuln_mult=1.0, size_mult=1.0):
    lef, u, total = DRAWS[risk_id]
    n = poisson_from_uniform(u, lef * vuln_mult)
    return total[np.arange(RUNS), n].astype(np.float64) * size_mult


def expected(risk, vuln_mult=1.0, size_mult=1.0):
    per_event = pert_mean(risk["primary"]) + pert_mean(risk["slef"]) * pert_mean(risk["secondary"])
    return pert_mean(risk["tef"]) * pert_mean(risk["vuln"]) * vuln_mult * per_event * size_mult
