"""Cards, a shuffled deck and the value of a seven card hand."""

import hashlib

RANKS = "23456789TJQKA"
SUITS = "cdhs"
DECK = [r + s for r in RANKS for s in SUITS]
VALUE = {r: i for i, r in enumerate(RANKS)}


def shuffled(rng):
    deck = DECK[:]
    rng.shuffle(deck)
    return deck


def fingerprint(deck):
    return hashlib.sha256("".join(deck).encode()).hexdigest()[:24]


def _straight(values):
    """Highest card of the best straight in a set of rank values, or None."""
    present = set(values)
    if 12 in present:
        present.add(-1)
    for high in range(12, 2, -1):
        if all(high - i in present for i in range(5)):
            return high
    return None


def strength(cards):
    """A tuple that compares the way poker hands do."""
    counts, suits = {}, {}
    for card in cards:
        value = VALUE[card[0]]
        counts[value] = counts.get(value, 0) + 1
        suits.setdefault(card[1], []).append(value)
    flush = next((sorted(v, reverse=True) for v in suits.values() if len(v) >= 5), None)
    if flush and (high := _straight(flush)) is not None:
        return (8, high)
    groups = sorted(counts.items(), key=lambda item: (item[1], item[0]), reverse=True)
    ranks = sorted(counts, reverse=True)
    first, n = groups[0]
    if n == 4:
        return (7, first, max(r for r in ranks if r != first))
    if n == 3 and len(groups) > 1 and groups[1][1] >= 2:
        return (6, first, groups[1][0])
    if flush:
        return (5, *flush[:5])
    if (high := _straight(counts)) is not None:
        return (4, high)
    if n == 3:
        return (3, first, *[r for r in ranks if r != first][:2])
    if n == 2 and len(groups) > 1 and groups[1][1] == 2:
        second = groups[1][0]
        return (2, first, second, max(r for r in ranks if r not in (first, second)))
    if n == 2:
        return (1, first, *[r for r in ranks if r != first][:3])
    return (0, *ranks[:5])
