"""Reinforcement learning over a 24 hour day: move supply temperature and fan speed every 15 minutes.

Tabular Q-learning trained on the fitted model (never on the facility), with a safety shield that removes
moves the model says would break the inlet limit. Scored on the facility simulator.
"""

from functools import lru_cache

import numpy as np

from . import plant
from .model import ThermalModel

STEPS = 96
SUPPLY = np.arange(16.0, 24.01, 1.0)
FAN = np.round(np.arange(0.4, 1.001, 0.1), 2)
MOVES = [(ds, df) for ds in (-1, 0, 1) for df in (-1, 0, 1)]
LEVELS = np.linspace(0.8, 1.4, 25)
LAG = 0.6
MARGIN_C = 1.0


def day_load() -> np.ndarray:
    """Load multiplier per 15 minutes: daytime swing plus an evening batch job."""
    slot = np.arange(STEPS)
    base = 1.0 + 0.1 * np.sin((slot - 36) / STEPS * 2 * np.pi)
    batch = np.where((slot >= 72) & (slot < 88), 0.22, 0.0)
    return base + batch


def price() -> np.ndarray:
    hour = np.arange(STEPS) // 4
    return np.where((hour >= 16) & (hour < 21), 0.24, 0.09)


@lru_cache(maxsize=1)
def _fixed_tables():
    level = np.zeros((len(LEVELS), len(SUPPLY), len(FAN)))
    power = np.zeros_like(level)
    for a, scale in enumerate(LEVELS):
        loads = plant.BASE_LOAD * scale
        for b, supply in enumerate(SUPPLY):
            for c, fan in enumerate(FAN):
                power[a, b, c] = plant.cooling_power_kw(loads.sum(), supply, fan, (1, 1, 1))
    return power


def tables(model: ThermalModel | None) -> np.ndarray:
    """Hottest inlet per (load level, supply, fan). With a model: its upper bound. Without: the facility."""
    out = np.zeros((len(LEVELS), len(SUPPLY), len(FAN)))
    for a, scale in enumerate(LEVELS):
        for b, supply in enumerate(SUPPLY):
            for c, fan in enumerate(FAN):
                state = plant.State(tuple(plant.BASE_LOAD * scale), float(supply), float(fan))
                temps = model.upper(state) if model else plant.true_inlets(state)
                out[a, b, c] = temps.max()
    return out


def _level(scale: np.ndarray) -> np.ndarray:
    return np.abs(LEVELS[None, :] - np.atleast_1d(scale)[:, None]).argmin(axis=1)


def _neighbours(b: np.ndarray, c: np.ndarray):
    ds = np.array([m[0] for m in MOVES])
    df = np.array([m[1] for m in MOVES])
    return (np.clip(b[:, None] + ds, 0, len(SUPPLY) - 1), np.clip(c[:, None] + df, 0, len(FAN) - 1))


def _outcome(hot, power, weights, t, level, b, c, moved, temp_prev):
    temp = temp_prev + LAG * (hot[level, b, c] - temp_prev)
    cost = power[level, b, c] * 0.25 * price()[t]
    near = np.maximum(0.0, temp - (plant.INLET_LIMIT - MARGIN_C))
    over = np.maximum(0.0, temp - plant.INLET_LIMIT)
    reward = -(weights[0] * cost + weights[1] * (0.3 * near**2 + 3.0 * over) + weights[2] * 0.15 * moved)
    return temp, reward


def _shield(hot, level, b, c):
    nb, nc = _neighbours(b, c)
    nxt = hot[level[:, None], nb, nc]
    safe = nxt <= plant.INLET_LIMIT
    fallback = np.zeros_like(safe)
    fallback[np.arange(len(b)), nxt.argmin(axis=1)] = True
    return np.where(safe.any(axis=1)[:, None], safe, fallback), nb, nc


def _policy_return(q, safe, levels, target, reward) -> float:
    """Return of the policy learned so far, run from today's setpoints on the model."""
    state = int(np.abs(SUPPLY - 18).argmin()) * len(FAN) + int(np.abs(FAN - 0.7).argmin())
    total = 0.0
    for t in range(STEPS):
        action = int(np.where(safe[levels[t], state], q[t, state], -1e9).argmax())
        total += float(reward[t, state, action])
        state = int(target[state, action])
    return total


def train(model: ThermalModel, weights: tuple, iterations: int = 250, envs: int = 512, seed: int = 0):
    hot, power = tables(model), _fixed_tables()
    rng = np.random.default_rng(seed)
    load = day_load()
    levels = _level(load)
    n_states, n_moves = len(SUPPLY) * len(FAN), len(MOVES)
    b, c = np.divmod(np.arange(n_states), len(FAN))
    nb, nc = _neighbours(b, c)
    target = nb * len(FAN) + nc
    safe = np.stack([_shield(hot, np.full(n_states, lv), b, c)[0] for lv in range(len(LEVELS))])
    moved = np.array([abs(ds) + abs(df) for ds, df in MOVES])
    # Training uses the settled temperature so that (time, setpoints) is the whole state.
    reward = np.stack([
        _outcome(hot, power, weights, t, levels[t], nb, nc, moved[None, :], hot[levels[t], nb, nc])[1]
        for t in range(STEPS)
    ])
    q = np.zeros((STEPS, n_states, n_moves))
    curve = []
    path = np.zeros((STEPS, envs), dtype=int)
    for it in range(iterations):
        epsilon = max(0.1, 1.0 - it / (iterations * 0.7))
        rate = 1.0 if it < iterations * 0.8 else 0.5
        state = rng.integers(0, n_states, envs)
        for t in range(STEPS):
            # Exploring starts: half the walkers jump to random setpoints so every state keeps being visited.
            restart = rng.random(envs) < 0.5
            state = np.where(restart, rng.integers(0, n_states, envs), state)
            mask = safe[levels[t], state]
            values = np.where(mask, q[t, state], -1e9)
            explore = np.where(mask, rng.random((envs, n_moves)), -1.0)
            random_move = restart | (rng.random(envs) < epsilon)
            action = np.where(random_move, explore.argmax(axis=1), values.argmax(axis=1))
            path[t] = state * n_moves + action
            state = target[state, action]
        # Updating the episode last step first carries late costs (the evening peak) back in one pass.
        for t in range(STEPS - 1, -1, -1):
            cells = path[t]
            gained = reward[t].ravel()[cells]
            if t + 1 < STEPS:
                future = np.where(safe[levels[t + 1]], q[t + 1], -1e9).max(axis=1)
                gained = gained + future[target.ravel()[cells]]
            error = gained - q[t].ravel()[cells]
            count = np.bincount(cells, minlength=n_states * n_moves)
            step = np.bincount(cells, error, minlength=n_states * n_moves) / np.maximum(count, 1)
            q[t] += rate * step.reshape(n_states, n_moves)
        if it % 5 == 0 or it == iterations - 1:
            curve.append(_policy_return(q, safe, levels, target, reward))
    return q.reshape(STEPS, len(SUPPLY), len(FAN), n_moves), curve


def rollout(model: ThermalModel, weights: tuple, policy: str, q: np.ndarray | None = None) -> dict:
    """One day on the facility. `policy`: fixed (today's setpoints), greedy (best next move only) or rl."""
    plan_hot, real_hot, power = tables(model), tables(None), _fixed_tables()
    load = day_load()
    b = np.array([int(np.abs(SUPPLY - 18).argmin())])
    c = np.array([int(np.abs(FAN - 0.7).argmin())])
    temp = real_hot[_level(load[:1]), b, c]
    belief = plan_hot[_level(load[:1]), b, c]
    series, cost, kwh, over, moves, peak = [], 0.0, 0.0, 0, 0, 0.0
    for t in range(STEPS):
        level = _level(load[t : t + 1])
        move = (0, 0)
        if policy != "fixed":
            mask, nb, nc = _shield(plan_hot, level, b, c)
            if policy == "rl":
                score = q[t, b, c]
            else:
                moved = np.array([abs(m[0]) + abs(m[1]) for m in MOVES])[None, :]
                _, score = _outcome(plan_hot, power, weights, t, level[:, None], nb, nc, moved, belief[:, None])
            action = int(np.where(mask, score, -1e9).argmax())
            move = MOVES[action]
            b, c = nb[:, action], nc[:, action]
        moves += abs(move[0]) + abs(move[1])
        temp = temp + LAG * (real_hot[level, b, c] - temp)
        belief = belief + LAG * (plan_hot[level, b, c] - belief)
        kw = float(power[level, b, c][0])
        cost += kw * 0.25 * float(price()[t])
        kwh += kw * 0.25
        over += int(temp[0] > plant.INLET_LIMIT)
        peak = max(peak, float(temp[0]))
        series.append({"inlet": round(float(temp[0]), 2), "supply": float(SUPPLY[b[0]]), "fan": float(FAN[c[0]]),
                       "it_kw": round(float(plant.BASE_LOAD.sum() * load[t]), 1), "cooling_kw": round(kw, 1)})
    return {"cost": round(cost, 2), "kwh": round(kwh, 1), "peak_inlet": round(peak, 2),
            "minutes_over": over * 15, "moves": moves, "series": series}


def compare(model: ThermalModel, weights: tuple) -> dict:
    q, curve = train(model, weights)
    results = {name: rollout(model, weights, name, q) for name in ("fixed", "greedy", "rl")}
    return {"results": results, "curve": curve, "episodes": 250 * 512,
            "weights": {"energy": weights[0], "thermal": weights[1], "wear": weights[2]}}
