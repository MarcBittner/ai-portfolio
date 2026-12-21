from collections import deque

TENANTS = {
    "ml-features": {"team": "ML platform", "quota": 24, "base": 20, "slo_s": 5},
    "product-analytics": {"team": "Product analytics", "quota": 40, "base": 30, "slo_s": 15},
    "trust-safety": {"team": "Trust and safety", "quota": 16, "base": 10, "slo_s": 5},
}
CAPACITY = sum(t["quota"] for t in TENANTS.values())
POLICIES = {
    "shared-fifo": "One pool, one queue: events are processed in arrival order.",
    "quota": "Each tenant has reserved slots; spare slots go to whoever has the oldest backlog.",
}
TICKS = 160


def _arrivals(tick: int, noisy: str, factor: int, burst: tuple[int, int]) -> dict[str, int]:
    return {n: t["base"] * (factor if n == noisy and burst[0] <= tick < burst[1] else 1) for n, t in TENANTS.items()}


def simulate(policy: str, noisy: str = "product-analytics", factor: int = 5, burst: tuple[int, int] = (10, 30)) -> dict:
    order = list(TENANTS)
    shared: deque = deque()
    queues = {n: deque() for n in order}
    lag = {n: [] for n in order}
    for tick in range(TICKS):
        for n, c in _arrivals(tick, noisy, factor, burst).items():
            (shared if policy == "shared-fifo" else queues[n]).append([tick, order.index(n), n, c])
        if policy == "shared-fifo":
            _serve(shared, CAPACITY)
        else:
            left = CAPACITY
            for n in order:
                left -= _serve(queues[n], min(TENANTS[n]["quota"], left))
            while left > 0:
                waiting = [n for n in order if queues[n]]
                if not waiting:
                    break
                n = min(waiting, key=lambda x: queues[x][0][0])
                left -= _serve(queues[n], left)
        for n in order:
            q = shared if policy == "shared-fifo" else queues[n]
            heads = [b[0] for b in q if b[2] == n and b[3] > 0]
            lag[n].append(tick - min(heads) if heads else 0)
    return {"policy": policy, "note": POLICIES[policy], "noisy": noisy, "lag": lag,
            "tenants": [{"tenant": n, "team": TENANTS[n]["team"], "slo_s": TENANTS[n]["slo_s"], "max_lag_s": max(lag[n]),
                         "ticks_over_slo": sum(1 for x in lag[n] if x > TENANTS[n]["slo_s"]), "meets_slo": max(lag[n]) <= TENANTS[n]["slo_s"]} for n in order]}


def _serve(q: deque, cap: int) -> int:
    used = 0
    while q and used < cap:
        b = q[0]
        take = min(b[3], cap - used)
        b[3] -= take
        used += take
        if b[3] == 0:
            q.popleft()
    return used
