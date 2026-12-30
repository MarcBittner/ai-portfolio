"""The same equations in JAX. Not used by the web service; the tests hold the two together."""

import math

import jax
import jax.numpy as jnp

from orbitfit import model

jax.config.update("jax_enable_x64", True)


def _f(s, drag, sun):
    x, y, vx, vy = s
    r2 = x * x + y * y
    r = jnp.sqrt(r2)
    g = -model.MU / (r2 * r)
    rho = model.RHO0 * jnp.exp(-(r - model.R0) / model.SCALE_H)
    k = -500.0 * rho * drag * jnp.sqrt(vx * vx + vy * vy)
    w = model.PENUMBRA_KM
    lit = 1 - jax.nn.sigmoid(-x / w) * jax.nn.sigmoid((model.RE - jnp.abs(y)) / w)
    return jnp.array([vx, vy, g * x + k * vx - sun * lit * model.SUN_P / 1000, g * y + k * vy])


def final_position(theta, seconds: float, dt: float):
    drag, sun, dr, dv = theta
    n = max(1, math.ceil(seconds / dt - 1e-9))
    h = seconds / n
    s0 = jnp.array([model.R0 + dr, 0.0, 0.0, math.sqrt(model.MU / model.R0) + dv * 0.001])

    def step(s, _):
        k1 = _f(s, drag, sun)
        k2 = _f(s + h / 2 * k1, drag, sun)
        k3 = _f(s + h / 2 * k2, drag, sun)
        k4 = _f(s + h * k3, drag, sun)
        return s + h / 6 * (k1 + 2 * k2 + 2 * k3 + k4), None

    return jax.lax.scan(step, s0, None, length=n)[0][:2]
