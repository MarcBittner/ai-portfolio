"""A small per-customer routing table and a decision tracer: given a customer, the
client's geography and what is currently down, return the POP and origin the router
would choose and every rule it evaluated on the way. Deterministic; the model only
narrates the trace."""

from __future__ import annotations

POP_REGION = {"iad-1": "us-east", "iad-2": "us-east", "sfo-1": "us-west",
              "fra-1": "eu-central", "fra-2": "eu-central", "sin-1": "ap-southeast",
              "syd-1": "ap-southeast", "gru-1": "sa-east"}
GEO_POPS = {
    "north-america-east": ("iad-1", "iad-2", "sfo-1"),
    "north-america-west": ("sfo-1", "iad-1", "iad-2"),
    "europe": ("fra-1", "fra-2", "iad-1"),
    "asia": ("sin-1", "syd-1", "sfo-1"),
    "south-america": ("gru-1", "iad-1", "iad-2"),
}
ORIGINS = ("us-east-1", "us-west-1", "eu-central-1", "ap-southeast-1")
_RTT = {("us-east", "us-east"): 4, ("us-east", "us-west"): 62, ("us-east", "eu-central"): 90,
        ("us-east", "ap-southeast"): 220, ("us-east", "sa-east"): 120,
        ("us-west", "us-west"): 4, ("us-west", "eu-central"): 150,
        ("us-west", "ap-southeast"): 170, ("us-west", "sa-east"): 175,
        ("eu-central", "eu-central"): 4, ("eu-central", "ap-southeast"): 160,
        ("eu-central", "sa-east"): 200, ("ap-southeast", "ap-southeast"): 4,
        ("ap-southeast", "sa-east"): 310, ("sa-east", "sa-east"): 4}
CUSTOMERS = {
    "cust-0042": {"home": "us-east-1", "failover": "eu-central-1", "residency": None,
                  "pinned_pop": None},
    "cust-0007": {"home": "eu-central-1", "failover": None, "residency": "eu",
                  "pinned_pop": None},
    "cust-0314": {"home": "ap-southeast-1", "failover": "us-west-1", "residency": None,
                  "pinned_pop": None},
    "cust-0101": {"home": "us-west-1", "failover": "us-east-1", "residency": None,
                  "pinned_pop": "sfo-1"},
}


class RouteError(ValueError):
    pass


def rtt(pop: str, origin: str) -> int:
    a, b = POP_REGION[pop], origin.rsplit("-", 1)[0]
    return _RTT.get((a, b)) or _RTT[(b, a)]


def options() -> dict:
    return {"customers": CUSTOMERS, "geos": list(GEO_POPS), "pops": list(POP_REGION),
            "origins": list(ORIGINS)}


def decide(customer: str, geo: str, drained_pops: list[str] | None = None,
           down_origins: list[str] | None = None) -> dict:
    if customer not in CUSTOMERS:
        raise RouteError(f"unknown customer {customer!r}")
    if geo not in GEO_POPS:
        raise RouteError(f"unknown geography {geo!r}")
    drained = set(drained_pops or [])
    down = set(down_origins or [])
    if bad := (drained - set(POP_REGION)) | (down - set(ORIGINS)):
        raise RouteError(f"unknown name(s): {', '.join(sorted(bad))}")
    cfg = CUSTOMERS[customer]
    trace: list[dict] = []

    def step(rule: str, matched: bool, note: str) -> None:
        trace.append({"id": f"r{len(trace) + 1}", "rule": rule, "matched": matched,
                      "note": note})

    step("tenant lookup", True, f"{customer} is homed on {cfg['home']}.")
    if cfg["residency"]:
        step("data residency", True, f"{customer} may only be served from "
             f"{cfg['residency']} origins, so cross-region failover is not allowed.")
    else:
        step("data residency", False, f"{customer} has no residency constraint.")

    pop = None
    if cfg["pinned_pop"] and cfg["pinned_pop"] not in drained:
        pop = cfg["pinned_pop"]
        step("pinned POP", True, f"{customer} is pinned to {pop} and it is healthy.")
    else:
        if cfg["pinned_pop"]:
            step("pinned POP", False, f"{cfg['pinned_pop']} is drained; falling back to "
                 "the nearest POP.")
        else:
            step("pinned POP", False, f"{customer} has no pinned POP.")
        for cand in GEO_POPS[geo]:
            if cand in drained:
                step("nearest POP", False, f"{cand} is drained, skipping it.")
                continue
            pop = cand
            step("nearest POP", True, f"{cand} is the nearest healthy POP for {geo}.")
            break
    if pop is None:
        return _result(customer, geo, None, None, trace, "No healthy POP serves this "
                       "geography.")

    origin = cfg["home"]
    if origin not in down:
        step("origin health", True, f"Home origin {origin} is up.")
    else:
        step("origin health", False, f"Home origin {origin} is down.")
        alt = cfg["failover"]
        if alt is None:
            step("failover", False, "No failover origin is permitted for this customer.")
            return _result(customer, geo, pop, None, trace,
                           "No eligible origin: the home origin is down and the "
                           "customer's rules forbid failing over.")
        if alt in down:
            step("failover", False, f"Failover origin {alt} is also down.")
            return _result(customer, geo, pop, None, trace,
                           "No eligible origin: home and failover origins are down.")
        origin = alt
        step("failover", True, f"Failing over to {alt}.")
    ms = rtt(pop, origin)
    step("latency estimate", True, f"{pop} to {origin} is about {ms} ms.")
    return _result(customer, geo, pop, origin, trace,
                   f"Route to {pop}, then {origin}, about {ms} ms to the origin.", ms)


def _result(customer, geo, pop, origin, trace, summary, ms=None) -> dict:
    return {"customer": customer, "geo": geo, "pop": pop, "origin": origin,
            "routed": origin is not None, "summary": summary, "latency_ms": ms,
            "trace": trace}
