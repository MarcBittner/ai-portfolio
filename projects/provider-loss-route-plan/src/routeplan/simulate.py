"""What a route table does when a provider is gone at the busiest minute."""
from .catalog import Catalog, Route


class World:
    """The catalogue plus what the recorded answers showed about each provider."""

    def __init__(self, catalog: Catalog, contracts: dict[str, dict]):
        self.catalog, self.contracts = catalog, contracts

    def why_not(self, route: Route, target: str) -> str | None:
        got = self.catalog.serves(target, route.model)
        if not got:
            return "no offer"
        home = self.catalog.home(target)
        seen = self.contracts.get(home)
        if seen and not seen["chat"]:
            return "stream breaks"
        if seen and route.need == "tools" and not seen["tools"]:
            return "tool calls break"
        if route.private and next(p for p in self.catalog.providers if p.id == home).keeps_prompts:
            return "keeps prompts"
        if got.ttft_ms > route.max_ttft_ms:
            return "too slow"
        return None

    def cost(self, route: Route, target: str) -> float:
        """$ per million tokens as billed: with the input the provider overcounts and the cache price it honours."""
        got = self.catalog.serves(target, route.model)
        if not hasattr(got, "input"):
            return 0.0  # a dedicated endpoint is paid by the day, used or not
        seen = self.contracts.get(got.provider) or {"over": 1.0, "cache": True}
        cached = got.cached if got.cached is not None and seen["cache"] else got.input
        fresh = 1 - route.cache_hit
        return route.input_share * seen["over"] * (fresh * got.input + route.cache_hit * cached) + \
            (1 - route.input_share) * got.output


def revenue(route: Route) -> float:
    """$ per million tokens."""
    return route.input_share * route.price_input + (1 - route.input_share) * route.price_output


def paths(world: World, route: Route, plan: dict | None, down: str | None) -> list[tuple[float, list[str]]]:
    """(thousand tokens a minute, targets tried in order). A plan names where a lost share goes; a plain table
    walks one fallback list for every kind of loss."""
    home = world.catalog.home
    weights = plan["weights"] if plan else route.weights
    out = []
    for target, share in weights.items():
        amount = route.peak_ktpm * share / 100
        if amount <= 0:
            continue
        if plan is None:
            out.append((amount, [t for t in [target, *(f for f in route.fallbacks if f != target)] if home(t) != down]))
        elif home(target) != down:
            out.append((amount, [target]))
    if plan and down:
        lost = route.peak_ktpm * sum(s for t, s in weights.items() if home(t) == down) / 100
        for target, share in plan["if_down"].get(down, {}).items():
            out.append((lost * share / 100, [target]))
        out.append((lost * (1 - sum(plan["if_down"].get(down, {}).values()) / 100), []))
    return out


def run(world: World, table: dict[str, dict] | None = None, down: str | None = None) -> dict:
    """A provider over its limit refuses the same share of everybody's requests, newcomers or not. The refused ones
    go to the next name on their own list, which can push that provider over its limit too. Routes that `table` leaves
    out run on the catalogue's own weights and fallbacks."""
    catalog = world.catalog
    routes = {r.id: r for r in catalog.routes}
    parcels = [(rid, amount, path) for rid, r in routes.items()
               for amount, path in paths(world, r, (table or {}).get(rid), down)]
    accept = dict.fromkeys(catalog.targets(), 1.0)
    for _ in range(400):
        asked = dict.fromkeys(accept, 0.0)
        for _, amount, path in parcels:
            for target in path:
                asked[target] += amount
                amount *= 1 - accept[target]
        new = {t: min(1.0, catalog.limit(t) / a) if a else 1.0 for t, a in asked.items()}
        moved = max(abs(new[t] - accept[t]) for t in accept)
        accept = {t: (accept[t] + new[t]) / 2 if moved > 0.2 else new[t] for t in accept}
        if moved < 1e-7:
            break
    load = dict.fromkeys(accept, 0.0)
    out = {}
    for rid, route in routes.items():
        flows, left = {}, 0.0
        for owner, amount, path in parcels:
            if owner != rid:
                continue
            for target in path:
                flows[target] = flows.get(target, 0) + amount * accept[target]
                amount *= 1 - accept[target]
            left += amount
        for t, f in flows.items():
            load[t] += f
        bad = {t: why for t in flows if flows[t] > 1e-6 and (why := world.why_not(route, t))}
        per_day = route.day_mtok / route.peak_ktpm
        served = sum(flows.values())
        broken = sum(flows[t] for t in bad)
        out[rid] = {
            "shares": {t: round(100 * f / route.peak_ktpm, 1) for t, f in flows.items() if f > 1e-6},
            "unserved": left, "broken": broken, "bad": bad,
            "revenue_day": served * per_day * revenue(route),
            "cost_day": sum(f * per_day * world.cost(route, t) for t, f in flows.items()),
        }
    total = sum(r.peak_ktpm for r in catalog.routes)
    fixed = sum(d.cost_day for d in catalog.dedicated)
    return {
        "routes": out, "load": {t: round(v, 1) for t, v in load.items()},
        "refusing": [t for t in accept if accept[t] < 0.9995 and catalog.home(t) != down],
        "unserved": 100 * sum(x["unserved"] for x in out.values()) / total,
        "broken": 100 * sum(x["broken"] for x in out.values()) / total,
        "cost_day": fixed + sum(x["cost_day"] for x in out.values()),
        "revenue_day": sum(x["revenue_day"] for x in out.values()),
    }
