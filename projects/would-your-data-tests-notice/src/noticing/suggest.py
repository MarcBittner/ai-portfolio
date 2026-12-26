"""Which tests to add: the most yearly mistakes noticed for the time there is."""
from dataclasses import dataclass

STEP = 5  # minutes


@dataclass(frozen=True)
class Offer:
    """One way to spend time in one program: the mistakes it would notice, as bits, and the tests it takes."""
    minutes: int
    mask: int
    tests: tuple[int, ...]


def cheapest(masks: list[int], minutes: list[int]) -> dict[int, tuple[int, tuple[int, ...]]]:
    """For each set of mistakes that tests can notice together: the least time, and the tests. Exact."""
    best: dict[int, tuple[int, tuple[int, ...]]] = {0: (0, ())}
    for i, mask in enumerate(masks):
        for had, (cost, chosen) in list(best.items()):
            both, total = had | mask, cost + minutes[i]
            if both != had and (both not in best or (total, len(chosen) + 1) < (best[both][0], len(best[both][1]))):
                best[both] = (total, (*chosen, i))
    return best


def offers(masks: list[int], minutes: list[int], missed: int) -> list[Offer]:
    masks = [m & missed for m in masks]
    return [Offer(cost, mask, tests) for mask, (cost, tests) in cheapest(masks, minutes).items()]


def spend(programs: list[list[Offer]], weights: list[list[int]], budget: int) -> list[Offer]:
    """One offer per program, so that the most yearly mistakes are noticed within the budget; at equal gain the least time."""
    def gain(p: int, mask: int) -> int:
        return sum(w for i, w in enumerate(weights[p]) if mask >> i & 1)

    slots = budget // STEP
    # best[s] = (gain, -minutes, picks) with at most s slots used
    best: list[tuple[int, int, tuple[Offer, ...]]] = [(0, 0, ())] * (slots + 1)
    for p, options in enumerate(programs):
        # Only the best gain for each amount of time can be part of an answer.
        by_time: dict[int, tuple[int, Offer]] = {}
        for o in options:
            g = gain(p, o.mask)
            if o.minutes <= budget and (o.minutes not in by_time or (g, -len(o.tests)) > (by_time[o.minutes][0], -len(by_time[o.minutes][1].tests))):
                by_time[o.minutes] = (g, o)
        following = []
        for s in range(slots + 1):
            top = None
            for minutes, (g, o) in by_time.items():
                rest = s * STEP - minutes
                if rest < 0:
                    continue
                had = best[rest // STEP]
                new = (had[0] + g, had[1] - minutes, (*had[2], o))
                if top is None or new[:2] > top[:2]:
                    top = new
            following.append(top)
        best = following
    return list(best[slots][2])
