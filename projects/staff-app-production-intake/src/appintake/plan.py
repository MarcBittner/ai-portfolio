"""Chooses which apps the team takes this cycle: the most first-year worth that fits three limits at once.

Every combination is tried, so the answer is exact. That is cheap because one cycle has at most 15 candidates.
"""
LIMITS = ("engineer", "security", "support")


def _sets(items: list[dict]) -> list[tuple]:
    """Every combination as (worth, engineer, security, support, bitmask)."""
    sets = [(0, 0, 0, 0, 0)]
    for i, x in enumerate(items):
        sets += [(n + x["net"], e + x["engineer"], s + x["security"], u + x["support"], bits | 1 << i)
                 for n, e, s, u, bits in sets]
    return sets


def _best(sets, limits, must: int = 0):
    fits = [s for s in sets if s[4] & must == must and all(s[i + 1] <= limits[k] for i, k in enumerate(LIMITS))]
    return max(fits, key=lambda s: (s[0], -s[1], -s[4]), default=None)


def _over(items: list[dict], limits: dict) -> list[dict]:
    needs = {k: sum(x[k] for x in items) for k in LIMITS}
    return [{"limit": k, "needs": needs[k], "have": limits[k]} for k in LIMITS if needs[k] > limits[k]]


def choose(items: list[dict], limits: dict, pins: list[str]) -> dict:
    items = sorted(items, key=lambda x: x["id"])
    index = {x["id"]: 1 << i for i, x in enumerate(items)}
    sets = _sets(items)

    def names(bits: int) -> list[str]:
        return [i for i, b in index.items() if bits & b]

    must = sum(index[p] for p in set(pins) if p in index)
    free, best = _best(sets, limits), _best(sets, limits, must)
    empty = {"taken": [], "value": 0, "used": dict.fromkeys(LIMITS, 0), "waiting": {}, "levers": [], "pin_cost": 0,
             "pin_pushes_out": [], "impossible": []}
    if best is None:
        return {**empty, "impossible": _over([x for x in items if index[x["id"]] & must], limits)}

    waiting = {}
    for x in items:
        bit = index[x["id"]]
        if best[4] & bit:
            continue
        other = _best(sets, limits, must | bit)
        if other:
            waiting[x["id"]] = {"pushes_out": names(best[4] & ~other[4]), "loses": best[0] - other[0]}
        elif over := _over([x], limits):
            waiting[x["id"]] = {"never_fits": over}
        else:
            waiting[x["id"]] = {"blocked_by_pins": names(must)}

    levers = []
    for i, k in enumerate(LIMITS, 1):
        others = [j for j in (1, 2, 3) if j != i]
        better = [s for s in sets if s[4] & must == must and s[0] > best[0]
                  and all(s[j] <= limits[LIMITS[j - 1]] for j in others)]
        if better:
            least = min(s[i] for s in better)
            s = max((s for s in better if s[i] == least), key=lambda s: s[0])
            levers.append({"limit": k, "extra": least - limits[k], "gain": s[0] - best[0],
                           "adds": names(s[4] & ~best[4]), "drops": names(best[4] & ~s[4])})
    return {**empty, "taken": names(best[4]), "value": best[0], "used": dict(zip(LIMITS, best[1:4], strict=True)),
            "waiting": waiting, "levers": levers, "pin_cost": free[0] - best[0],
            "pin_pushes_out": names(free[4] & ~best[4]) if must else []}
