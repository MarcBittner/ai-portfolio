"""The estimator in five builds, and the slow reference they are held against.

Lift is the coefficient of each video in a weighted regression of the view after on the video and the view before,
fitted once per group. A draw gives each person a random weight (exponential, mean one: the Bayesian bootstrap) and
fits again. Exponential weights are used because they are never zero, so no small group can vanish from a draw.
"""

from collections.abc import Callable
from dataclasses import dataclass

import numpy as np

from .data import Test

SEED = 20_260
CHUNK = 50  # draws per task
CHUNKS = 40


def design(test: Test) -> np.ndarray:
    dummies = (test.video[:, None] == np.arange(1, len(test.videos) + 1)).astype(float)
    centred = (test.before - test.before.mean())[:, None]
    return np.hstack([np.ones((len(test.video), 1)), dummies, centred])


def reference(test: Test, draws: np.ndarray) -> np.ndarray:
    """As the research notebook does it: one least-squares fit per draw and group, straight from the rows."""
    x = design(test)
    out = np.empty((len(draws), len(test.groups), len(test.videos)))
    for d, draw in enumerate(draws):
        for g, mask in enumerate(test.members):
            root = np.sqrt(test.weight[mask] * draw[mask])
            fit = np.linalg.lstsq(x[mask] * root[:, None], test.after[mask] * root, rcond=None)[0]
            out[d, g] = fit[1:-1]
    return out.reshape(len(draws), -1)


def solve_each(test: Test, draws: np.ndarray, weight: np.ndarray | None = None) -> np.ndarray:
    x = design(test)
    weight = test.weight if weight is None else weight
    out = np.empty((len(draws), len(test.groups), len(test.videos)))
    for g, mask in enumerate(test.members):
        rows, after = x[mask], test.after[mask]
        for d, draw in enumerate(draws):
            weighted = rows * (weight[mask] * draw[mask])[:, None]
            out[d, g] = np.linalg.solve(weighted.T @ rows, weighted.T @ after)[1:-1]
    return out.reshape(len(draws), -1)


def solve_batch(test: Test, draws: np.ndarray) -> np.ndarray:
    """All draws at once: each entry of X'WX is a dot product of the draw with a column that never changes."""
    x = np.hstack([design(test), test.after[:, None]])
    size = x.shape[1]
    upper = np.triu_indices(size)
    products = x[:, upper[0]] * x[:, upper[1]] * test.weight[:, None]
    out = np.empty((len(draws), len(test.groups), len(test.videos)))
    for g, mask in enumerate(test.members):
        moments = np.empty((len(draws), size, size))
        flat = draws[:, mask] @ products[mask]
        moments[:, upper[0], upper[1]] = flat
        moments[:, upper[1], upper[0]] = flat
        out[:, g] = np.linalg.solve(moments[:, :-1, :-1], moments[:, :-1, -1:])[:, 1:-1, 0]
    return out.reshape(len(draws), -1)


def solve_small_weights(test: Test, draws: np.ndarray) -> np.ndarray:
    small = np.maximum(np.round(test.weight), 1).astype(np.uint8)
    return solve_each(test, draws, small)


class Worker:
    """What one worker process keeps between tasks."""

    def __init__(self, seed: int = SEED):
        self.seed = seed
        self.stream = np.random.default_rng(seed)


def draw_by_chunk(worker: Worker, chunk: int, people: int) -> np.ndarray:
    rng = np.random.default_rng(np.random.SeedSequence(worker.seed, spawn_key=(chunk,)))
    return rng.standard_exponential((CHUNK, people))


def draw_from_stream(worker: Worker, chunk: int, people: int) -> np.ndarray:
    return worker.stream.standard_exponential((CHUNK, people))


def joint_interval(point: np.ndarray, draws: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """One width for all cells: the 95th percentile of the largest standardised error in each draw."""
    error = draws.std(axis=0, ddof=1)
    largest = np.abs((draws - point) / error).max(axis=1)
    width = np.quantile(largest, 0.95) * error
    return point - width, point + width


def plain_interval(point: np.ndarray, draws: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    width = 1.96 * draws.std(axis=0, ddof=1)
    return point - width, point + width


@dataclass(frozen=True)
class Build:
    id: str
    name: str
    change: str
    solve: Callable = solve_each
    draw: Callable = draw_by_chunk
    interval: Callable = joint_interval
    append: bool = False


BUILDS = {
    build.id: build
    for build in (
        Build("production", "In production", "One solve per draw and group."),
        Build("stream", "Faster draws", "Each worker opens its random stream once, not once per chunk.",
              solve=solve_batch, draw=draw_from_stream),
        Build("append", "Append results", "Writes each chunk first and tells the queue after, in two short commits.",
              solve=solve_batch, append=True),
        Build("small", "Smaller weights", "Stores survey weights in one byte each to save memory.",
              solve=solve_small_weights),
        Build("plain", "Plain 95% intervals", "Uses 1.96 standard errors for each cell and skips the pass over all cells.",
              solve=solve_batch, interval=plain_interval),
        Build("batch", "Batched solve", "Solves all draws of a chunk in one matrix call.", solve=solve_batch),
    )
}


def point_estimate(test: Test, build: Build) -> np.ndarray:
    return build.solve(test, np.ones((1, len(test.video))))[0]
