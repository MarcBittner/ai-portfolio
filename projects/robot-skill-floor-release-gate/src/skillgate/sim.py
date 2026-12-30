"""A one-axis arm that carries a tote 0.8 m and sets it down. The policy is how fast to move and how hard to correct."""
import random
from functools import lru_cache

DT = 0.01
STEPS = 320
TARGET = 0.8
SPEED_LIMIT = 0.9
FORCE_LIMIT = 120.0
POLICIES = [(t, kp, kd, ki) for t in (1.5, 1.9, 2.4) for kp in (60, 120, 250, 450, 600, 900) for kd in (20, 45, 80, 110, 140) for ki in (0, 120, 500)]


def plan(move_s):
    """Minimum-jerk path to the target."""
    path = []
    for i in range(STEPS):
        s = min(1.0, i * DT / move_s)
        path.append((TARGET * s ** 3 * (10 - 15 * s + 6 * s * s), TARGET * 30 * s * s * (1 - s) ** 2 / move_s))
    return path


PLANS = {t: plan(t) for t in {p[0] for p in POLICIES}}


def episode(policy, mass, friction, delay_ms, noise_m, seed=0, trace=None):
    """Returns (placed, too_fast, seconds_to_settle)."""
    move_s, kp, kd, ki = policy
    path = PLANS[move_s]
    gauss = random.Random(seed).gauss
    lag = round(delay_ms / 1000 / DT)
    x = v = total = 0.0
    seen = [(0.0, 0.0)]
    peak = far = 0.0
    settled = None
    for i in range(STEPS):
        ox, ov = seen[i - lag if i > lag else 0]
        rx, rv = path[i - lag if i > lag else 0]
        err = rx - ox - gauss(0, noise_m)
        total += err * DT
        force = kp * err + kd * (rv - ov) + ki * total
        force = FORCE_LIMIT if force > FORCE_LIMIT else -FORCE_LIMIT if force < -FORCE_LIMIT else force
        if v == 0.0:
            new_v = 0.0 if -friction <= force <= friction else (force - (friction if force > 0 else -friction)) / mass * DT
        else:
            new_v = v + (force - (friction if v > 0 else -friction)) / mass * DT
            if new_v * v < 0 and -friction <= force <= friction:
                new_v = 0.0
        v = new_v
        x += v * DT
        seen.append((x, v))
        if trace is not None and i % 4 == 0:
            trace.append((round(x, 3), round(v, 3)))
        if v > peak or -v > peak:
            peak = abs(v)
            if peak > 3:
                break
        if x > far:
            far = x
        if -0.02 < x - TARGET < 0.02 and -0.05 < v < 0.05:
            settled = i if settled is None else settled
        else:
            settled = None
    placed = settled is not None and settled * DT <= 2.8 and far - TARGET < 0.03
    return placed, peak > SPEED_LIMIT, (settled if settled is not None else STEPS) * DT


def _score(policy, worlds):
    ok = fast = 0
    for n, (mass, friction, delay) in enumerate(worlds):
        placed, too_fast, _ = episode(policy, mass, friction, delay, 0.003, n)
        ok += placed and not too_fast
        fast += too_fast
    return (ok - 3 * fast) / len(worlds), policy[0], ok


@lru_cache(maxsize=256)
def train(worlds):
    """Picks the policy that places the most totes in the training worlds; ties go to the slower, gentler move."""
    short = sorted(POLICIES, key=lambda p: _score(p, worlds[::5])[:2], reverse=True)[:30]
    best = max(short, key=lambda p: _score(p, worlds)[:2])
    return best, _score(best, worlds)[2]
