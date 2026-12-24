"""The cheapest route table that still answers when any one provider is gone at the peak.

One linear program holds the normal day and every loss at once, so a provider's spare room is not promised twice
within one loss. Healthy traffic stays where it is during a loss."""
import numpy as np
from scipy.optimize import linprog
from scipy.sparse import coo_matrix

from .simulate import World, revenue

STAY = 0.01  # a move must save more than 1% of the route's dearest allowed price, or the table churns for cents


def whole(shares: dict[str, float], total: int = 100) -> dict[str, int]:
    """Whole percents that add up to the total, by largest remainder."""
    summed = sum(shares.values())
    if summed <= 1e-9 or not total:
        return {}
    exact = {t: total * s / summed for t, s in shares.items()}
    out = {t: int(e) for t, e in exact.items()}
    for t in sorted(exact, key=lambda t: out[t] - exact[t])[: total - sum(out.values())]:
        out[t] += 1
    return {t: n for t, n in out.items() if n}


def solve(world: World, survive: float, spare: float, stay: float = STAY) -> dict[str, dict]:
    """`survive`: percent of peak tokens that must be answered in the worst loss. `spare`: percent kept free."""
    catalog = world.catalog
    routes, targets = catalog.routes, catalog.targets()
    losses = [p.id for p in catalog.providers]
    pairs = [(i, t) for i, r in enumerate(routes) for t in targets if not world.why_not(r, t)]
    peak = [r.peak_ktpm for r in routes]
    names = {}

    def var(*key):
        return names.setdefault(key, len(names))

    for i, t in pairs:
        var("x", i, t)
        var("moved", i, t)
        for s in losses:
            if catalog.home(t) != s:
                var("y", s, i, t)
    for i in range(len(routes)):
        var("none", None, i)
        for s in losses:
            var("none", s, i)
    var("worst")
    n = len(names)
    le, eq = ([], [], [], []), ([], [], [], [])

    def row(box, terms, bound):
        k = len(box[3])
        for v, c in terms:
            box[0].append(k)
            box[1].append(v)
            box[2].append(c)
        box[3].append(bound)

    cost = np.zeros(n)
    for i, r in enumerate(routes):
        mine = [t for j, t in pairs if j == i]
        row(eq, [(var("x", i, t), 1) for t in mine] + [(var("none", None, i), 1)], peak[i])
        for s in losses:
            cost[var("none", s, i)] = 1e-2 * r.day_mtok / r.peak_ktpm * (revenue(r) + 1)
            row(eq, [(var("y", s, i, t), 1) for t in mine if catalog.home(t) != s] + [(var("none", s, i), 1)], peak[i])
        per_day = r.day_mtok / r.peak_ktpm
        prices = [world.cost(r, t) for t in mine] or [0]
        for t in mine:
            x, now = var("x", i, t), peak[i] * r.weights.get(t, 0) / 100
            cost[x] = per_day * world.cost(r, t)
            cost[var("moved", i, t)] = stay / 2 * per_day * max(prices)  # a move counts where it leaves and where it lands
            row(le, [(x, 1), (var("moved", i, t), -1)], now)
            row(le, [(x, -1), (var("moved", i, t), -1)], -now)
            for s in losses:
                if catalog.home(t) != s:
                    row(le, [(x, 1), (var("y", s, i, t), -1)], 0)
                    cost[var("y", s, i, t)] = 1e-3 * per_day * world.cost(r, t)
    for t in targets:
        room = catalog.limit(t) * (1 - spare / 100)
        row(le, [(var("x", i, t), 1) for i, u in pairs if u == t], room)
        for s in losses:
            if catalog.home(t) != s:
                row(le, [(var("y", s, i, t), 1) for i, u in pairs if u == t], room)
    for s in losses:
        row(le, [(var("none", s, i), 1) for i in range(len(routes))] + [(var("worst"), -1)], 0)

    def go(c, bounds):
        a_ub = coo_matrix((le[2], (le[0], le[1])), shape=(len(le[3]), n)).tocsr()
        a_eq = coo_matrix((eq[2], (eq[0], eq[1])), shape=(len(eq[3]), n)).tocsr()
        got = linprog(c, A_ub=a_ub, b_ub=le[3], A_eq=a_eq, b_eq=eq[3], bounds=bounds, method="highs")
        if not got.success:
            raise ArithmeticError(got.message)
        return got

    # First: how little can go unanswered at all. A normal minute counts far more than a loss.
    c = np.zeros(n)
    c[var("worst")] = 1
    for i in range(len(routes)):
        c[var("none", None, i)] = 1e4
    bounds = [(0, None)] * n
    least = go(c, bounds).x
    allowed = max(least[var("worst")], sum(peak) * (1 - survive / 100))
    bounds[var("worst")] = (0, allowed * (1 + 1e-7) + 1e-6)
    for i in range(len(routes)):
        bounds[var("none", None, i)] = (0, least[var("none", None, i)] + 1e-6)
    x = go(cost, bounds).x

    table = {}
    for i, r in enumerate(routes):
        mine = [t for j, t in pairs if j == i]
        now = {t: x[var("x", i, t)] for t in mine}
        weights = whole(now, round(100 * sum(now.values()) / peak[i]))
        if_down = {}
        for s in losses:
            gone = sum(v for t, v in now.items() if catalog.home(t) == s)
            if not any(catalog.home(t) == s for t in weights) or gone <= 1e-6:
                continue
            extra = {t: max(0.0, x[var("y", s, i, t)] - now[t]) for t in mine if catalog.home(t) != s}
            if_down[s] = whole(extra, min(100, round(100 * sum(extra.values()) / gone)))
        table[r.id] = {"weights": weights, "if_down": if_down}
    return table
