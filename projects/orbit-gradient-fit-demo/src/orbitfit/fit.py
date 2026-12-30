"""Recover the parameters from noisy position fixes, with their uncertainty."""

import math
import random

from orbitfit import model

TRUTH = (0.22, 0.30, 0.80, -0.60)
GUESS = (0.05, 0.05, 0.0, 0.0)
PERIOD = 2 * math.pi * math.sqrt(model.R0**3 / model.MU)


def observation_times(orbits: int, per_orbit: int = 12, gap: bool = True):
    times = [PERIOD * (i + 1) / per_orbit for i in range(orbits * per_orbit)]
    # A ground network does not see the middle of each orbit.
    return [t for i, t in enumerate(times) if not gap or not 4 <= i % per_orbit <= 6]


def observe(times, noise_km: float, seed: int):
    rng = random.Random(seed)
    truth = model.simulate(TRUTH, times, 5.0)
    return [c + rng.gauss(0.0, noise_km) for xy in truth for c in xy]


def solve(a, b):
    n = len(b)
    m = [row[:] + [b[i]] for i, row in enumerate(a)]
    for c in range(n):
        p = max(range(c, n), key=lambda r: abs(m[r][c]))
        m[c], m[p] = m[p], m[c]
        if abs(m[c][c]) < 1e-30:
            raise ValueError("the observations do not determine every parameter")
        for r in range(n):
            if r != c:
                f = m[r][c] / m[c][c]
                m[r] = [x - f * y for x, y in zip(m[r], m[c], strict=True)]
    return [m[i][n] / m[i][i] for i in range(n)]


def _normal(rows, res, noise):
    jtj = [[sum(r[i] * r[j] for r in rows) / noise**2 for j in range(4)] for i in range(4)]
    jtr = [sum(r[i] * e for r, e in zip(rows, res, strict=True)) / noise**2 for i in range(4)]
    return jtj, jtr


def fit(orbits: int = 3, noise_km: float = 0.1, seed: int = 1, dt: float = 30.0, iterations: int = 10):
    """Levenberg-Marquardt, with the Jacobian taken through the simulator."""
    times = observation_times(orbits)
    obs = observe(times, noise_km, seed)

    def evaluate(theta):
        values, rows = model.jacobian(theta, times, dt)
        res = [o - v for o, v in zip(obs, values, strict=True)]
        chi = sum(e * e for e in res) / (noise_km**2 * len(res))
        return chi, res, rows

    theta, lam = list(GUESS), 1e-3
    chi, res, rows = evaluate(theta)
    history = [{"step": 0, "misfit": chi, "theta": theta[:]}]
    for it in range(1, iterations + 1):
        jtj, jtr = _normal(rows, res, noise_km)
        damped = [[v * (1 + lam) if i == j else v for j, v in enumerate(r)] for i, r in enumerate(jtj)]
        delta = solve(damped, jtr)
        trial = [a + d for a, d in zip(theta, delta, strict=True)]
        t_chi, t_res, t_rows = evaluate(trial)
        if t_chi < chi:
            gain = chi - t_chi
            theta, chi, res, rows, lam = trial, t_chi, t_res, t_rows, lam / 5
            history.append({"step": it, "misfit": chi, "theta": theta[:]})
            if gain < 1e-4:
                break
        else:
            lam *= 10
    jtj, _ = _normal(rows, res, noise_km)
    sigma = [math.sqrt(max(0.0, solve(jtj, [float(i == k) for i in range(4)])[k])) for k in range(4)]
    residuals = [
        {"hours": t / 3600, "km": math.hypot(res[2 * i], res[2 * i + 1])}
        for i, t in enumerate(times)
    ]
    return {
        "observations": len(times),
        "hours": times[-1] / 3600,
        "history": history,
        "parameters": [
            {
                "name": model.LABELS[n][0],
                "unit": model.LABELS[n][1],
                "start": GUESS[i],
                "found": theta[i],
                "sigma": sigma[i],
                "truth": TRUTH[i],
                "off_in_sigmas": abs(theta[i] - TRUTH[i]) / sigma[i] if sigma[i] else None,
            }
            for i, n in enumerate(model.PARAMS)
        ],
        "misfit": chi,
        "residuals": residuals,
    }
