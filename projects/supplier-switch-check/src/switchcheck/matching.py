"""Best one to one pairing on dates: as many pairs as possible, then as few days apart, then the closest wording."""
from collections.abc import Sequence

NO_PAIR = 10**9
DAY = 1000
SMALL = 40


def likeness_gap(a: str, b: str) -> int:
    x, y = set(a.upper().split()), set(b.upper().split())
    return DAY - 1 - (DAY - 1) * len(x & y) // max(1, len(x | y))


def _assign(cost: list[list[int]]) -> list[int]:
    """Hungarian method, rows <= columns; returns the column of every row."""
    n, m = len(cost), len(cost[0])
    u, v, owner, way = [0] * (n + 1), [0] * (m + 1), [0] * (m + 1), [0] * (m + 1)
    for i in range(1, n + 1):
        owner[0], j0 = i, 0
        least, used = [float("inf")] * (m + 1), [False] * (m + 1)
        while True:
            used[j0] = True
            i0, delta, j1 = owner[j0], float("inf"), 0
            for j in range(1, m + 1):
                if used[j]:
                    continue
                reduced = cost[i0 - 1][j - 1] - u[i0] - v[j]
                if reduced < least[j]:
                    least[j], way[j] = reduced, j0
                if least[j] < delta:
                    delta, j1 = least[j], j
            for j in range(m + 1):
                if used[j]:
                    u[owner[j]] += delta
                    v[j] -= delta
                else:
                    least[j] -= delta
            j0 = j1
            if owner[j0] == 0:
                break
        while j0:
            owner[j0], j0 = owner[way[j0]], way[j0]
    column = [0] * n
    for j in range(1, m + 1):
        if owner[j]:
            column[owner[j] - 1] = j - 1
    return column


def _in_order(a, b, limit):
    """Large groups: points on a line have a best pairing that never crosses, so a table over both sorted lists finds it."""
    a, b = sorted(a), sorted(b)
    n, m = len(a), len(b)
    best = [[(0, 0)] * (m + 1) for _ in range(n + 1)]
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            top = max(best[i - 1][j], best[i][j - 1])
            gap = abs(a[i - 1][0] - b[j - 1][0])
            if gap <= limit:
                pairs, days = best[i - 1][j - 1]
                top = max(top, (pairs + 1, days - gap))
            best[i][j] = top
    pairs, i, j = [], n, m
    while i and j:
        if best[i][j] == best[i - 1][j]:
            i -= 1
        elif best[i][j] == best[i][j - 1]:
            j -= 1
        else:
            i, j = i - 1, j - 1
            pairs.append((a[i][2], b[j][2]))
    return pairs


def pair(left: Sequence[tuple[int, str]], right: Sequence[tuple[int, str]], limit: int) -> list[tuple[int, int]]:
    """Pairs of positions in two lists of (day, wording); dates at most `limit` days apart."""
    a = [(day, text, i) for i, (day, text) in enumerate(left)]
    b = [(day, text, i) for i, (day, text) in enumerate(right)]
    pairs: list[tuple[int, int]] = []
    # Records further apart than the limit never compete, so each cluster of dates is solved alone.
    points = sorted([(p[0], 0, p) for p in a] + [(p[0], 1, p) for p in b])
    clusters, last = [], None
    for day, which, point in points:
        if last is None or day - last > limit:
            clusters.append(([], []))
        clusters[-1][which].append(point)
        last = day
    for x, y in clusters:
        if not x or not y:
            continue
        if max(len(x), len(y)) > SMALL:
            pairs += _in_order(x, y, limit)
            continue
        swap = len(x) > len(y)
        rows, columns = (y, x) if swap else (x, y)
        cost = [[abs(r[0] - c[0]) * DAY + likeness_gap(r[1], c[1]) if abs(r[0] - c[0]) <= limit else NO_PAIR
                 for c in columns] for r in rows]
        for r, j in enumerate(_assign(cost)):
            if cost[r][j] < NO_PAIR:
                one, two = rows[r][2], columns[j][2]
                pairs.append((two, one) if swap else (one, two))
    return pairs
