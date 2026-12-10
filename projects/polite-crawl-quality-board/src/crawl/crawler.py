"""asyncio crawler: per-host pacing, bounded queue to a slower writer, jittered retries, circuit breaker."""

from __future__ import annotations

import asyncio
import random
from collections import Counter, defaultdict

from .web import HOSTS, Web

MAX_TRIES = 4
BREAKER = 3


async def crawl(polite: bool = True, workers: int = 8, queue_size: int = 5, tick: float = 0.02, seed: int = 7) -> dict:
    web, rng = Web(tick), random.Random(seed)
    frontier: asyncio.Queue = asyncio.Queue()
    for h in HOSTS:
        for n in range(h.pages):
            frontier.put_nowait((h.name, n, 1))
    out: asyncio.Queue = asyncio.Queue(maxsize=queue_size if polite else 0)
    locks: dict[str, asyncio.Lock] = defaultdict(asyncio.Lock)
    ready_at: Counter = Counter()
    gap: dict[str, float] = {h.name: 0.3 for h in HOSTS}
    fails: Counter = Counter()
    stats: Counter = Counter()
    statuses: dict[str, Counter] = defaultdict(Counter)
    records: dict[str, dict] = {}
    failures: dict[str, dict] = {}
    open_hosts: set[str] = set()
    peak = 0
    timeline: list[str] = []

    def give_up(host: str, n: int, why: str, wire: list[str]) -> None:
        stats["dead_letter"] += 1
        failures.setdefault(host, {"host": host, "reason": why, "pages": [], "wire": wire})["pages"].append(n)

    def trip(host: str, why: str) -> None:
        if host not in open_hosts:
            open_hosts.add(host)
            timeline.append(f"{web.clock():.0f}s circuit open for {host}: {why}")

    async def fetch_one(host: str, n: int, attempt: int) -> None:
        nonlocal peak
        if polite and host in open_hosts:
            stats["skipped_open_circuit"] += 1
            failures[host]["pages"].append(n)
            return
        # One request in flight per host, spaced by that host's current gap.
        if polite:
            async with locks[host]:
                wait = ready_at[host] - web.clock()
                if wait > 0:
                    await web.sleep(wait)
                if host in open_hosts:
                    stats["skipped_open_circuit"] += 1
                    failures[host]["pages"].append(n)
                    return
                r = await web.get(host, n)
                if r.status == 200 and r.body == {}:
                    stats["rendered"] += 1
                    r = await web.get(host, n, render=True)
                if r.status == 429:
                    gap[host] = min(gap[host] * 2 + 0.5, 4.0)
                    ready_at[host] = web.clock() + 2.0
                else:
                    ready_at[host] = web.clock() + gap[host]
        else:
            r = await web.get(host, n)
        stats["requests"] += 1
        statuses[host][r.status] += 1

        if r.status == 200 and r.body:
            fails[host] = 0
            await out.put({**r.body, "source": host})
            peak = max(peak, out.qsize())
            return
        if r.status == 200:
            give_up(host, n, "empty page", r.wire)
            return
        if r.status in (0, 302, 403):
            fails[host] += 1
            give_up(host, n, {0: "name did not resolve", 302: "redirected to login", 403: "blocked"}[r.status], r.wire)
            if polite and (r.status != 0 or fails[host] >= BREAKER):
                trip(host, failures[host]["reason"])
            return
        if attempt >= MAX_TRIES:
            give_up(host, n, f"still {r.status} after {attempt} tries", r.wire)
            return
        stats["retries"] += 1
        if polite:
            await web.sleep(rng.uniform(0, 0.5 * 2**attempt))
        frontier.put_nowait((host, n, attempt + 1))

    async def fetcher() -> None:
        while True:
            item = await frontier.get()
            try:
                await fetch_one(*item)
            finally:
                frontier.task_done()

    async def writer() -> None:
        while True:
            rec = await out.get()
            await web.sleep(0.25)
            records[rec["id"]] = rec
            out.task_done()

    n_workers = workers if polite else frontier.qsize()
    tasks = [asyncio.create_task(fetcher()) for _ in range(n_workers)] + [asyncio.create_task(writer())]
    try:
        await frontier.join()
        await out.join()
    finally:
        for t in tasks:
            t.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
    total = sum(h.pages for h in HOSTS)
    hosts = []
    for h in HOSTS:
        got = sum(1 for r in records.values() if r["source"] == h.name)
        hosts.append({"host": h.name, "pages": h.pages, "collected": got,
                      "statuses": {("dns" if k == 0 else str(k)): v for k, v in sorted(statuses[h.name].items())},
                      "circuit": "open" if h.name in open_hosts else "closed", "banned": h.name in web.banned})
    return {"polite": polite, "seconds": round(web.clock()), "pages": total, "collected": len(records),
            "requests": stats["requests"], "retries": stats["retries"], "rendered": stats["rendered"],
            "dead_letter": stats["dead_letter"], "skipped": stats["skipped_open_circuit"],
            "peak_queue": peak, "queue_limit": queue_size if polite else None,
            "banned": sorted(web.banned), "hosts": hosts, "failures": list(failures.values()),
            "timeline": timeline, "records": list(records.values())}
