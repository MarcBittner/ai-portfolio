"""M/M/c queue: Poisson arrivals, exponential service times, one first-come queue."""
import functools
import heapq
import math
import random

MAX_UTIL = 0.85


def erlang_c(servers: int, offered: float) -> float:
    """Chance that a request has to wait; offered = arrival rate / rate of one server."""
    if offered >= servers:
        return 1.0
    b = 1.0
    for k in range(1, servers + 1):
        b = offered * b / (k + offered * b)
    return servers * b / (servers - offered * (1.0 - b))


@functools.lru_cache(maxsize=4096)
def p99_ms(rate: float, service_ms: float, servers: int) -> float:
    """99th percentile of waiting plus service, in milliseconds."""
    mu = 1000.0 / service_ms
    theta = servers * mu - rate
    if theta <= 0:
        return math.inf
    wait = erlang_c(servers, rate / mu)

    def tail(t: float) -> float:
        base = math.exp(-mu * t)
        if abs(theta - mu) < 1e-9 * mu:
            waited = (1.0 + mu * t) * base
        else:
            waited = (theta * base - mu * math.exp(-theta * t)) / (theta - mu)
        return (1.0 - wait) * base + wait * waited

    lo, hi = 0.0, 1.0 / mu
    while tail(hi) > 0.01:
        hi *= 2
    for _ in range(50):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if tail(mid) > 0.01 else (lo, mid)
    return hi * 1000.0


def floor_ms(service_ms: float) -> float:
    """p99 of the service time alone: no number of replicas goes below it."""
    return service_ms * math.log(100)


def holds(rate: float, service_ms: float, servers: int, slo_ms: float) -> bool:
    return rate <= MAX_UTIL * servers * 1000.0 / service_ms and p99_ms(rate, service_ms, servers) <= slo_ms


def replicas_needed(rate: float, service_ms: float, slots: int, slo_ms: float, most: int = 100_000) -> int | None:
    """Fewest replicas that keep p99 and the utilisation ceiling, or None when more than `most` would be needed."""
    if floor_ms(service_ms) >= slo_ms:
        return None
    lo = max(1, math.ceil(rate * service_ms / 1000.0 / MAX_UTIL / slots))
    if lo > most:
        return None
    hi = lo
    while not holds(rate, service_ms, hi * slots, slo_ms):
        if hi >= most:
            return None
        lo, hi = hi + 1, min(most, hi + max(1, hi // 8))
    while lo < hi:
        mid = (lo + hi) // 2
        lo, hi = (lo, mid) if holds(rate, service_ms, mid * slots, slo_ms) else (mid + 1, hi)
    return hi


def max_rate(replicas: int, service_ms: float, slots: int, slo_ms: float) -> float:
    """Highest arrival rate these replicas serve inside the target."""
    if replicas < 1 or floor_ms(service_ms) >= slo_ms:
        return 0.0
    servers = replicas * slots
    lo, hi = 0.0, MAX_UTIL * servers * 1000.0 / service_ms
    if holds(hi, service_ms, servers, slo_ms):
        return hi
    for _ in range(30):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if holds(mid, service_ms, servers, slo_ms) else (lo, mid)
    return lo


def simulate_p99_ms(rate: float, service_ms: float, servers: int, requests: int = 20000, seed: int = 7) -> float:
    """The same queue replayed request by request, as a check on the formula."""
    rng = random.Random(seed)
    mu = 1000.0 / service_ms
    # Start in a typical busy state so a short run is not dominated by an empty system.
    free = [rng.expovariate(mu) for _ in range(min(servers, int(rate / mu)))]
    free += [0.0] * (servers - len(free))
    heapq.heapify(free)
    now, took = 0.0, []
    for _ in range(requests):
        now += rng.expovariate(rate)
        start = max(now, free[0])
        end = start + rng.expovariate(mu)
        heapq.heapreplace(free, end)
        took.append(end - now)
    took.sort()
    return took[int(0.99 * (len(took) - 1))] * 1000.0
