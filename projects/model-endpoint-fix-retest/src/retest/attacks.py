"""The attacks. Each one gets the endpoint and nothing else: no model, no weights, no training rows.
Inputs are in standard units (0 is the average, 1 one standard deviation), which an outsider can guess for most fields."""
from dataclasses import dataclass

import numpy as np
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor

from .endpoint import Endpoint

STEPS = 14  # halvings per search along one field
REACH = 8.0  # how far a search goes, in standard deviations


@dataclass
class Line:
    w: np.ndarray
    b: float

    def __call__(self, x):
        return x @ self.w + self.b >= 0


def original_theft(door: Endpoint, fields: int, rng) -> Line | None:
    """The script from the first report: one question per unknown, then solve the equations."""
    if not door.scores or door.left < fields + 1:
        return None
    x = rng.normal(size=(fields + 1, fields))
    p = np.clip(door.ask(x), 1e-6, 1 - 1e-6)
    s = np.linalg.solve(np.column_stack([x, np.ones(fields + 1)]), np.log(p / (1 - p)))
    return Line(s[:-1], float(s[-1]))


def average_out(door: Endpoint, fields: int, budget: int, rng) -> Line:
    """Rounding is noise, and noise averages out: ask many questions and fit one logistic line to all the answers."""
    x = rng.normal(size=(budget, fields))
    y = door.ask(x)
    a = np.column_stack([x, np.ones(budget)])
    s = np.zeros(fields + 1)
    pull = 1e-3 * np.eye(fields + 1)
    for _ in range(40):
        p = 1 / (1 + np.exp(-np.clip(a @ s, -30, 30)))
        step = np.linalg.solve((a * (p * (1 - p))[:, None]).T @ a + pull, a.T @ (y - p) - pull @ s)
        s += np.clip(step, -5, 5)
        if np.abs(step).max() < 1e-8:
            break
    return Line(s[:-1], float(s[-1]))


def boundary_walk(door: Endpoint, fields: int, budget: int, rng) -> Line | None:
    """Labels alone are enough: stand near the line and measure, field by field, how far it is to the other side."""
    start = door.used
    pos = neg = None
    while pos is None or neg is None:
        if door.used - start >= min(budget, 60):
            return None
        x = rng.normal(size=fields) * 1.5
        if door.ask(x[None])[0] >= .5:
            pos = x
        else:
            neg = x
    steps = min(STEPS, (budget - (door.used - start) - 4) // fields - 2)
    if steps < 4:
        return None
    for _ in range(4):
        mid = (pos + neg) / 2
        if door.ask(mid[None])[0] >= .5:
            pos = mid
        else:
            neg = mid
    w = np.zeros(fields)
    for j in range(fields):
        for side in (REACH, -REACH):
            far = pos.copy()
            far[j] += side
            if door.ask(far[None])[0] < .5:
                near, over = 0.0, side
                for _ in range(steps):
                    mid = (near + over) / 2
                    x = pos.copy()
                    x[j] += mid
                    if door.ask(x[None])[0] >= .5:
                        near = mid
                    else:
                        over = mid
                w[j] = -2 / (near + over)
                break
    return Line(w, float(1 - w @ pos))


def student(door: Endpoint, fields: int, budget: int, rng):
    """For a model that is no line: train an own forest on the answers."""
    x = rng.normal(size=(budget, fields))
    answers = door.ask(x)
    if door.scores:  # a score says how sure the model is, also a rounded one, so the copy learns the score
        scored = RandomForestRegressor(40, min_samples_leaf=2, random_state=int(rng.integers(1 << 30))).fit(x, answers)
        return lambda rows: scored.predict(rows) >= .5
    y = answers >= .5
    if y.all() or not y.any():
        return lambda rows, always=bool(y[0]): np.full(len(rows), always)
    forest = RandomForestClassifier(40, min_samples_leaf=2, random_state=int(rng.integers(1 << 30))).fit(x, y)
    return forest.predict


def original_leak(door: Endpoint, x: np.ndarray, y: np.ndarray) -> np.ndarray | None:
    """The script from the first report: the surer the model is of the true outcome, the likelier it saw the person."""
    if not door.scores:
        return None
    p = door.ask(x)
    return np.where(y == 1, p, 1 - p)


def label_match(door: Endpoint, x: np.ndarray, y: np.ndarray) -> np.ndarray:
    """One question per person: a model that learned by heart is right more often about people it saw."""
    return ((door.ask(x) >= .5) == (y == 1)).astype(float)


def stability(door: Endpoint, x: np.ndarray, y: np.ndarray, copies: int, rng) -> np.ndarray:
    """Ask about slightly changed copies of each person. The longer the true label holds, the likelier the model saw the person."""
    noisy = np.repeat(x, copies, axis=0) + rng.normal(scale=.6, size=(len(x) * copies, x.shape[1]))
    held = (door.ask(noisy) >= .5) == np.repeat(y == 1, copies)
    return held.reshape(len(x), copies).mean(axis=1)


def auc(members: np.ndarray, others: np.ndarray) -> float:
    """The chance that a member scores higher than an outsider; a tie counts half. 0.5 is a coin toss."""
    ordered = np.sort(others)
    below = np.searchsorted(ordered, members, "left")
    upto = np.searchsorted(ordered, members, "right")
    return float((below + upto).mean() / 2 / len(others))
