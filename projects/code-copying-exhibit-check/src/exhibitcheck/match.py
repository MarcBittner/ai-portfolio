"""Finds the same runs of tokens in two sides, in any order, each token used once."""
import heapq
from collections import defaultdict

SPOTS = 40            # places one short run is looked up at; more than that is a pattern, not a passage
WORK = 3_000_000      # tokens compared before the search is cut short


def grams(tokens, k):
    norms = [t.norm for t in tokens]
    return [hash(tuple(norms[i:i + k])) if tokens[i].file == tokens[i + k - 1].file else None
            for i in range(len(tokens) - k + 1)]


def tiles(a, b, k):
    """[(start in a, start in b, length)], longest first, and whether the search was cut short."""
    where = defaultdict(list)
    for j, g in enumerate(grams(b, k)):
        if g is not None:
            where[g].append(j)
    found, work, short = [], 0, False
    for i, g in enumerate(grams(a, k)):
        spots = where.get(g, ()) if g is not None else ()
        if len(spots) > SPOTS:
            short, spots = True, spots[:SPOTS]
        for j in spots:
            if i and j and same(a, i - 1, b, j - 1) and a[i - 1].file == a[i].file and b[j - 1].file == b[j].file:
                continue
            n = 0
            while (i + n < len(a) and j + n < len(b) and same(a, i + n, b, j + n)
                   and a[i + n].file == a[i].file and b[j + n].file == b[j].file):
                n += 1
            work += n
            if n >= k:
                alike = sum(a[i + x].text == b[j + x].text for x in range(n))
                found.append((-n, -alike, i, j))
            if work > WORK:
                return place(found, len(a), len(b), k), True
    return place(found, len(a), len(b), k), short


def same(a, i, b, j):
    return a[i].norm == b[j].norm


def place(found, size_a, size_b, k):
    used_a, used_b, out = bytearray(size_a), bytearray(size_b), []
    heapq.heapify(found)
    while found:
        n, alike, i, j = heapq.heappop(found)
        n = -n
        if not any(used_a[i:i + n]) and not any(used_b[j:j + n]):
            used_a[i:i + n] = used_b[j:j + n] = b"\1" * n
            out.append((i, j, n))
            continue
        start = None
        for x in range(n + 1):
            free = x < n and not used_a[i + x] and not used_b[j + x]
            if free and start is None:
                start = x
            elif not free and start is not None:
                if x - start >= k:
                    heapq.heappush(found, (start - x, alike, i + start, j + start))
                start = None
    return out


def covered(tokens, source, k):
    """For each token: does it lie in a run of k tokens that the source has as well?"""
    known = {g for g in grams(source, k) if g is not None}
    out = bytearray(len(tokens))
    for i, g in enumerate(grams(tokens, k)):
        if g in known:
            out[i:i + k] = b"\1" * k
    return out
