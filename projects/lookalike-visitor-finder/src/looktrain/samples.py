"""Training without labels: the history up to a day has to find the same visitor's following week."""

import numpy as np

from lookfinder import net, world

LONGEST = 64
WEEK_LONGEST = 24


def pair(views, rng):
    """(history up to a cut day, the week after it, cut day), or Nones. The history is cut to a random length."""
    for _ in range(4):
        cut = int(rng.integers(7, world.DAYS - 6))
        past = [v for v in views if v[0] <= cut]
        following = [v for v in views if cut < v[0] <= cut + 7]
        if past and following:
            length = int(round(float(np.exp(rng.uniform(np.log(2), np.log(LONGEST))))))
            return past[-length:], following[-WEEK_LONGEST:], cut
    return None, None, None


def batch(visitors, rng):
    """Page ids and day gaps of both halves. Reads nothing but the pages."""
    pairs = [p for p in (pair(v["views"], rng) for v in visitors) if p[0] is not None]
    cuts = np.array([cut for _, _, cut in pairs])
    past = net.tokens([p for p, _, _ in pairs], cuts + 1, LONGEST)
    following = net.tokens([f for _, f, _ in pairs], cuts + 8, WEEK_LONGEST)
    return (*past, *following)
