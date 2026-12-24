"""Which areas share fate, read from the code alone.

One step only: a fault uses something up, and every route that needs that thing directly is lost. What those
lost routes then use up themselves is not predicted; the lab measures it.
"""

from .scan.report import Result, RouteInfo

EVERYWHERE = ("address", "table")


def _needs(route: RouteInfo, what: str, name: str) -> bool:
    return {
        "event loop": True,
        "threads": route.uses_thread,
        "database pool": route.uses_db,
        "address": name in route.hosts,
        "table": name in route.tables,
    }[what]


def faults(result: Result, area: str) -> list[tuple[str, str]]:
    """What a fault in this area can use up, as (kind, name)."""
    kinds = {"blocks-loop": "event loop", "thread-wait": "threads", "holds-connection": "database pool"}
    found = []
    for finding in result.findings:
        if finding.rule in kinds and area in finding.areas:
            found.append((kinds[finding.rule], ""))
        elif finding.rule == "lock-no-limit" and finding.area == area:
            found.append(("table", finding.table))
    for route in result.routes:
        if route.area == area:
            found += [("address", host) for host in route.hosts]
    return list(dict.fromkeys(found))


def predict(result: Result, traffic: dict[str, float]) -> dict:
    areas = list(dict.fromkeys(route.area for route in result.routes))
    by_area = {a: [r for r in result.routes if r.area == a] for a in areas}
    rate = {a: sum(traffic.get(r.name, 0) for r in by_area[a]) for a in areas}
    grid: dict = {}
    for broken in areas:
        used = faults(result, broken)
        grid[broken] = {}
        for area in areas:
            lost = stays = 0.0
            via: list[str] = []
            for route in by_area[area]:
                hit = [(kind, name) for kind, name in used if _needs(route, kind, name)]
                share = traffic.get(route.name, 0)
                lost += share if hit else 0
                stays += share if any(kind in EVERYWHERE for kind, _ in hit) else 0
                via += [f"{kind} {name.lstrip('$')}".strip() for kind, name in hit]
            total = rate[area] or 1
            grid[broken][area] = {"lost": round(lost / total, 3), "stays": round(stays / total, 3),
                                  "via": list(dict.fromkeys(via))}
    return {
        "areas": areas,
        "traffic": rate,
        "uses_db": {a: sum(traffic.get(r.name, 0) for r in by_area[a] if r.uses_db) / (rate[a] or 1) for a in areas},
        "grid": grid,
    }
