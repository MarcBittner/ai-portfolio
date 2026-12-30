"""Planar orbit with gravity, air drag and sunlight pressure behind Earth's shadow.

Units: km and seconds. The Sun is in the +x direction. All objects are invented.
"""

import math

from orbitfit import dual as ad

MU = 398600.4418
RE = 6378.0
ALT = 500.0
R0 = RE + ALT
RHO0 = 6.0e-13  # kg/m^3 at ALT
SCALE_H = 60.0
SUN_P = 4.56e-6  # N/m^2
PENUMBRA_KM = 30.0

PARAMS = ("drag", "sun", "dr", "dv")
LABELS = {
    "drag": ("Drag coefficient, Cd·A/m", "m²/kg"),
    "sun": ("Sunlight coefficient, Cr·A/m", "m²/kg"),
    "dr": ("Start height error", "km"),
    "dv": ("Start speed error", "m/s"),
}


def lit(x, y, width: float | None):
    """Share of sunlight reaching (x, y). width None is the hard yes/no test."""
    if width is None:
        return 0.0 if ad.value(x) < 0 and abs(ad.value(y)) < RE else 1.0
    behind = ad.sigmoid(x * (-1.0 / width))
    side = y if ad.value(y) >= 0 else -y
    inside = ad.sigmoid((RE - side) * (1.0 / width))
    return 1.0 - behind * inside


def accel(x, y, vx, vy, drag, sun, width):
    r2 = x * x + y * y
    r = ad.sqrt(r2)
    g = -MU / (r2 * r)
    rho = RHO0 * ad.exp((r - R0) * (-1.0 / SCALE_H))
    speed = ad.sqrt(vx * vx + vy * vy)
    k = rho * drag * speed * (-0.5 * 1000.0)  # v in km/s: |v|v * 1e6 m²/s² / 1e3 m per km
    push = sun * lit(x, y, width) * (-SUN_P / 1000.0)
    return g * x + k * vx + push, g * y + k * vy


def _f(s, drag, sun, width):
    ax, ay = accel(s[0], s[1], s[2], s[3], drag, sun, width)
    return s[2], s[3], ax, ay


def _axpy(s, h, k):
    return tuple(a + k_ * h for a, k_ in zip(s, k, strict=True))


def step_euler(s, h, *p):
    return _axpy(s, h, _f(s, *p))


def step_midpoint(s, h, *p):
    return _axpy(s, h, _f(_axpy(s, h / 2, _f(s, *p)), *p))


def step_rk4(s, h, *p):
    k1 = _f(s, *p)
    k2 = _f(_axpy(s, h / 2, k1), *p)
    k3 = _f(_axpy(s, h / 2, k2), *p)
    k4 = _f(_axpy(s, h, k3), *p)
    return tuple(
        a + (b + c * 2 + d * 2 + e) * (h / 6)
        for a, b, c, d, e in zip(s, k1, k2, k3, k4, strict=True)
    )


STEPPERS = {"rk4": step_rk4, "midpoint": step_midpoint, "euler": step_euler}


def simulate(theta, times, dt: float, method: str = "rk4", width: float | None = PENUMBRA_KM):
    """Positions at each time. theta = (drag, sun, dr, dv), floats or duals."""
    drag, sun, dr, dv = theta
    speed = math.sqrt(MU / R0)
    s = (R0 + dr, 0.0 * dr, 0.0 * dv, speed + dv * 0.001)
    step = STEPPERS[method]
    out, t = [], 0.0
    for target in times:
        n = max(1, math.ceil((target - t) / dt - 1e-9))
        h = (target - t) / n
        for _ in range(n):
            s = step(s, h, drag, sun, width)
        t = target
        out.append((s[0], s[1]))
    return out


def jacobian(theta, times, dt, method="rk4", width=PENUMBRA_KM):
    """Positions and their derivatives to all four parameters, from one forward run."""
    seeds = [
        ad.Dual(v, tuple(1.0 if i == j else 0.0 for j in range(4))) for i, v in enumerate(theta)
    ]
    out = simulate(seeds, times, dt, method, width)
    values = [c.v for xy in out for c in xy]
    rows = [list(ad.grad(c, 4)) for xy in out for c in xy]
    return values, rows
