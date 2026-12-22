"""Three research prototypes and the engineering rewrites proposed for each."""

import math
import random

Orbit = tuple[float, float, float, float]


def _gravity(x: float, y: float) -> tuple[float, float]:
    r3 = (x * x + y * y) ** 1.5
    return -x / r3, -y / r3


def orbit_start(eccentricity: float = 0.5) -> Orbit:
    return 1.0 - eccentricity, 0.0, 0.0, math.sqrt((1 + eccentricity) / (1 - eccentricity))


def orbit_energy(state: Orbit) -> float:
    x, y, vx, vy = state
    return 0.5 * (vx * vx + vy * vy) - 1.0 / math.hypot(x, y)


def orbit_verlet(state: Orbit, dt: float, steps: int) -> Orbit:
    x, y, vx, vy = state
    for _ in range(steps):
        ax, ay = _gravity(x, y)
        vx, vy = vx + 0.5 * dt * ax, vy + 0.5 * dt * ay
        x, y = x + dt * vx, y + dt * vy
        ax, ay = _gravity(x, y)
        vx, vy = vx + 0.5 * dt * ax, vy + 0.5 * dt * ay
    return x, y, vx, vy


def orbit_rk4(state: Orbit, dt: float, steps: int) -> Orbit:
    """Runge-Kutta 4: higher order, but it does not preserve the orbit's energy."""

    def f(s):
        ax, ay = _gravity(s[0], s[1])
        return s[2], s[3], ax, ay

    s = state
    for _ in range(steps):
        k1 = f(s)
        k2 = f(tuple(a + 0.5 * dt * k for a, k in zip(s, k1, strict=True)))
        k3 = f(tuple(a + 0.5 * dt * k for a, k in zip(s, k2, strict=True)))
        k4 = f(tuple(a + dt * k for a, k in zip(s, k3, strict=True)))
        s = tuple(
            a + dt / 6 * (p + 2 * q + 2 * r + t)
            for a, p, q, r, t in zip(s, k1, k2, k3, k4, strict=True)
        )
    return s


def orbit_verlet_reuse(state: Orbit, dt: float, steps: int) -> Orbit:
    """Same scheme as the prototype, one force evaluation per step instead of two."""
    x, y, vx, vy = state
    ax, ay = _gravity(x, y)
    for _ in range(steps):
        vx, vy = vx + 0.5 * dt * ax, vy + 0.5 * dt * ay
        x, y = x + dt * vx, y + dt * vy
        ax, ay = _gravity(x, y)
        vx, vy = vx + 0.5 * dt * ax, vy + 0.5 * dt * ay
    return x, y, vx, vy


ROD_CELLS = 40


def rod_start() -> list[float]:
    return [1.0 if 18 <= i < 22 else 0.0 for i in range(ROD_CELLS)]


def heat_explicit(u: list[float], r: float, steps: int) -> list[float]:
    """Explicit finite difference with insulated ends. r = alpha*dt/dx^2."""
    for _ in range(steps):
        u = [
            v + r * ((u[i - 1] if i else v) - 2 * v + (u[i + 1] if i + 1 < len(u) else v))
            for i, v in enumerate(u)
        ]
    return u


def heat_implicit(u: list[float], r: float, steps: int) -> list[float]:
    """Backward Euler solved with the Thomas algorithm; stable for any step size."""
    n = len(u)
    diag = [1 + r * (1 if i in (0, n - 1) else 2) for i in range(n)]
    for _ in range(steps):
        c, d = [0.0] * n, [0.0] * n
        c[0], d[0] = -r / diag[0], u[0] / diag[0]
        for i in range(1, n):
            m = diag[i] + r * c[i - 1]
            c[i], d[i] = -r / m, (u[i] + r * d[i - 1]) / m
        out = d[:]
        for i in range(n - 2, -1, -1):
            out[i] = d[i] - c[i] * out[i + 1]
        u = out
    return u


HALF_LIFE = 5.0
ATOMS = 40_000
BLOCK = 1_000
ELAPSED = 7.0


def _survivors(rng: random.Random, atoms: int) -> int:
    rate = math.log(2) / HALF_LIFE
    return sum(rng.expovariate(rate) > ELAPSED for _ in range(atoms))


def decay_sequential(seed: int, workers: int) -> int:
    return _survivors(random.Random(seed), ATOMS)


def decay_seed_per_worker(seed: int, workers: int) -> int:
    share, extra = divmod(ATOMS, workers)
    return sum(
        _survivors(random.Random(seed * 1000 + w), share + (w < extra)) for w in range(workers)
    )


def decay_seed_per_block(seed: int, workers: int) -> int:
    """Random streams belong to fixed blocks of atoms, so the split across workers is irrelevant."""
    blocks = range(ATOMS // BLOCK)
    return sum(
        _survivors(random.Random(seed * 1_000_003 + b), BLOCK)
        for w in range(workers)
        for b in blocks[w::workers]
    )
