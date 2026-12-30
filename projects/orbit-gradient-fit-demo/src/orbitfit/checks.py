"""Where the gradients can be trusted, and where they break."""

import math
from functools import lru_cache

from orbitfit import dual as ad
from orbitfit import fit, model

STEPS_FD = (1e-3, 1e-3, 1e-3, 1e-3)
ARC = 3 * fit.PERIOD
TOLERANCE = 1e-4


def _final(theta, dt, method):
    x, y = model.simulate(theta, [ARC], dt, method)[0]
    return x, y


def gradient_check(dt: float = 30.0, method: str = "rk4"):
    """Automatic derivative of the final position against central differences."""
    _, rows = model.jacobian(fit.TRUTH, [ARC], dt, method)
    out = []
    for i, name in enumerate(model.PARAMS):
        h = STEPS_FD[i]
        up = list(fit.TRUTH)
        down = list(fit.TRUTH)
        up[i] += h
        down[i] -= h
        a, b = _final(up, dt, method), _final(down, dt, method)
        fd = [(p - q) / (2 * h) for p, q in zip(a, b, strict=True)]
        auto = [rows[0][i], rows[1][i]]
        err = math.dist(auto, fd) / math.hypot(*fd)
        out.append(
            {
                "name": model.LABELS[name][0],
                "automatic": math.hypot(*auto),
                "differences": math.hypot(*fd),
                "relative_error": err,
                "passes": err < TOLERANCE,
            }
        )
    return {"tolerance": TOLERANCE, "rows": out}


def shadow_gradient(width_km: float = 50.0, samples: int = 360, altitude_km: float = 500.0):
    """d(sunlit share of an orbit) / d(radius), where the exact answer is known."""
    r = model.RE + altitude_km
    exact_value = 1 - math.asin(model.RE / r) / math.pi
    exact_slope = model.RE / (math.pi * r * math.sqrt(r * r - model.RE**2))

    def share(width):
        radius = ad.Dual(r, (1.0,))
        total = 0.0
        for k in range(samples):
            angle = 2 * math.pi * (k + 0.5) / samples
            total = total + model.lit(radius * math.cos(angle), radius * math.sin(angle), width)
        total = total * (1.0 / samples)
        return ad.value(total), ad.grad(total, 1)[0]

    rows = []
    for label, width in (("Hard shadow (an if statement)", None), ("Soft edge", width_km)):
        v, g = share(width)
        err = abs(g - exact_slope) / exact_slope
        rows.append(
            {"model": label, "share": v, "gradient": g, "error": err, "usable": err < 0.1}
        )
    return {
        "exact_share": exact_value,
        "exact_gradient": exact_slope,
        "spacing_km": 2 * math.pi * r / samples,
        "width_km": width_km,
        "rows": rows,
    }


@lru_cache(maxsize=1)
def _reference():
    values, rows = model.jacobian(fit.TRUTH, [ARC], 5.0)
    return values, (rows[0][0], rows[1][0])


@lru_cache(maxsize=1)
def step_table():
    """Cost and error of each integrator and step size, over three orbits."""
    values, slope = _reference()
    rows = []
    for method, evals in (("euler", 1), ("midpoint", 2), ("rk4", 4)):
        for dt in (10.0, 30.0, 60.0, 120.0, 300.0):
            v, r = model.jacobian(fit.TRUTH, [ARC], dt, method)
            position = math.dist(v, values)
            gradient = math.dist((r[0][0], r[1][0]), slope) / math.hypot(*slope)
            rows.append(
                {
                    "method": method,
                    "dt": dt,
                    "force_calls": evals * math.ceil(ARC / dt),
                    "position_error_km": position,
                    "gradient_error": gradient,
                    "usable": position < 0.1 and gradient < 0.01,
                }
            )
    return {"limits": {"position_km": 0.1, "gradient": 0.01}, "rows": rows}
