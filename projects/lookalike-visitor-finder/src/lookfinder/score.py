"""One score for both methods: of the ten nearest, how many did the same thing in the week after."""

import numpy as np

TOP = 10


def nearest(queries, candidates):
    """Indices and closeness of the ten nearest candidates for each query row."""
    sims = queries @ candidates.T
    idx = np.argsort(-sims, axis=1, kind="stable")[:, :TOP]
    return idx, np.take_along_axis(sims, idx, 1)


def hits(did_query, did_candidates, idx):
    return ((did_candidates[idx] & did_query[:, None]) != 0).sum(1)


def at_random(did_query, did_candidates):
    """What picking ten at random gives on average, for each query."""
    return np.array([TOP * ((did_candidates & d) != 0).mean() for d in did_query])


def resample_range(per_visitor, rounds=2000, seed=7):
    """95 percent range of a mean, from drawing the visitors again."""
    rng = np.random.default_rng(seed)
    means = [per_visitor[rng.integers(0, len(per_visitor), len(per_visitor))].mean() for _ in range(rounds)]
    return float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))


def why(history, closeness, most=3):
    """Leave each page out in turn; the pages whose absence lowers the closeness most.

    `closeness(histories)` gives the closeness of each history to the one visitor being explained.
    """
    pages = list(dict.fromkeys(p for _, p in history))
    versions = [history] + [[v for v in history if v[1] != page] for page in pages]
    values = closeness(versions)
    drops = values[0] - values[1:]
    ranked = sorted(zip(pages, drops.tolist()), key=lambda x: -x[1])
    return [(page, drop) for page, drop in ranked[:most] if drop > 0]
