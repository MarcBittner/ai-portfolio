"""The true difference, known only because the mothers are made up.

For each compared member: her chance of an early birth having become a member that week, minus
her chance had she gone on as she would have (not a member that week, perhaps later).
"""

import numpy as np

from birthcheck import generator

DRAWS = 200


def _chance_by_talk_week(w: dict, rows: np.ndarray, days: np.ndarray) -> np.ndarray:
    """Chance of an early birth for a mother pregnant at `days`, for each week a first talk could fall in.

    The last column is for no talk at all.
    """
    week = np.arange(generator.WEEKS)
    er_before = (w["er_day"][rows][:, :, None] < week[None, None, :] * 7).sum(axis=1)
    hazard = generator._early_shape()[None, :] * w["risk"][rows, None] * np.exp(0.22 * np.minimum(er_before, 3))
    hazard = np.minimum(hazard, 0.6)
    ahead = np.clip((week[None, :] * 7 + 7 - days[:, None]) / 7, 0, 1)  # share of each week still to come
    talk = week[None, :, None]  # week of the first talk, by column
    on = week[None, None, :] > talk
    factor = np.where(on, 1 - w["plan"].effect, 1.0)
    factor = np.concatenate([factor, np.ones((1, 1, generator.WEEKS))], axis=1)
    out = np.empty((len(rows), generator.WEEKS + 1))
    for column in range(generator.WEEKS + 1):
        out[:, column] = 1 - np.prod(1 - hazard * ahead * factor[0, column], axis=1)
    return out


def true_difference(w: dict, people: np.ndarray, days: np.ndarray, definition: str, seed: int = 0) -> float:
    """Per 100 births, over the members `people` who met `definition` on day `days` of the pregnancy."""
    order = {name: i for i, name in enumerate(w["person"])}
    rows = np.array([order[p] for p in people])
    rng = np.random.default_rng([seed, 99])
    table = _chance_by_talk_week(w, rows, days)
    actual = w["talks"][rows, 0]
    with_program = table[np.arange(len(rows)), np.where(actual < 10_000, actual // 7, generator.WEEKS).astype(int)
                         .clip(0, generator.WEEKS)]

    week = np.arange(generator.WEEKS)
    x = {k: w[k][rows] for k in ("age", "distance", "earlier_early", "twins")}
    bp = (w["bp_day"][rows][:, None] < week * 7).astype(float)
    diab = (w["diab_day"][rows][:, None] < week * 7).astype(float)
    er = (w["er_day"][rows][:, :, None] < week[None, None, :] * 7).sum(axis=1)
    q = generator.join_chance(w["plan"], x, bp, diab, er)
    by_then = 1 - np.cumprod(1 - q, axis=1)  # chance of having signed up by the end of each week

    n = len(rows)
    draw = rng.random((n, DRAWS))
    signup_week = (draw[:, :, None] > by_then[:, None, :]).sum(axis=2)  # WEEKS means never
    signup = np.where(signup_week < generator.WEEKS, signup_week * 7 + rng.integers(0, 7, (n, DRAWS)), 10_000)
    talks = signup[:, :, None] + generator.talk_delays(rng, n * DRAWS).reshape(n, DRAWS, 3)
    met = {"signup": signup, "first_talk": talks[:, :, 0], "third_talk": talks[:, :, 2]}[definition]
    not_by_then = met > days[:, None]
    first = talks[:, :, 0]
    column = np.where(first < 10_000, np.minimum(first // 7, generator.WEEKS), generator.WEEKS)
    chance = table[np.arange(n)[:, None], column]
    going_on = (chance * not_by_then).sum(axis=1) / not_by_then.sum(axis=1)
    return float(100 * (with_program - going_on).mean())
