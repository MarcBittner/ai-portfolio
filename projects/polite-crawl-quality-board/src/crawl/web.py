"""A small simulated web: eight invented company-directory hosts, each misbehaving in one way."""

from __future__ import annotations

import asyncio
from collections import Counter
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Host:
    name: str
    fault: str
    pages: int
    latency: float = 0.2
    min_gap: float = 0.0


HOSTS = [
    Host("atlas-directory.example", "none", 12),
    Host("busy-registry.example", "rate_limit", 10, min_gap=1.0),
    Host("flaky-listings.example", "server_error", 10),
    Host("slow-archive.example", "slow", 8, latency=1.5),
    Host("moved-dns.example", "dns", 6),
    Host("members-only.example", "login_expired", 6),
    Host("script-shell.example", "js_render", 6),
    Host("redesigned-profiles.example", "layout_change", 8),
]
BY_NAME = {h.name: h for h in HOSTS}
CITIES = ["Austin", "Denver", "Lisbon", "Osaka", "Toronto", "Nairobi"]
INDUSTRIES = ["logistics", "software", "health", "energy", "retail"]


@dataclass
class Response:
    status: int
    body: dict | None
    wire: list[str] = field(default_factory=list)


def company(host: Host, n: int) -> dict:
    i = HOSTS.index(host) * 100 + n
    return {"id": f"{host.name.split('.')[0]}-{n}", "name": f"Example Company {i}",
            "city": CITIES[i % len(CITIES)], "industry": INDUSTRIES[i % len(INDUSTRIES)],
            "employees": 10 + (i * 37) % 900}


class Web:
    """One instance per crawl. Time is `clock()` in simulated seconds."""

    def __init__(self, tick: float):
        self.tick = tick
        self.hits: Counter = Counter()
        self.last: dict[str, float] = {}
        self.banned: set[str] = set()
        self.strikes: Counter = Counter()
        self.start: float | None = None

    def clock(self) -> float:
        now = asyncio.get_running_loop().time()
        if self.start is None:
            self.start = now
        return (now - self.start) / self.tick

    async def sleep(self, sim_seconds: float) -> None:
        await asyncio.sleep(sim_seconds * self.tick)

    async def get(self, host_name: str, n: int, *, render: bool = False) -> Response:
        h = BY_NAME[host_name]
        sent = self.clock()
        gap = sent - self.last.get(h.name, -1e9)
        self.last[h.name] = sent
        self.hits[(h.name, n)] += 1
        seen = self.hits[(h.name, n)]
        line = f"GET https://{h.name}/company/{n}"
        await self.sleep(h.latency)

        if h.fault == "dns":
            trace = [line, f"dns: query A {h.name}", "dns: response NXDOMAIN", "no TCP connection opened"]
            return Response(0, None, trace)
        wire = [line, "dns: resolved 203.0.113.7", "tcp+tls: established"]
        if h.name in self.banned:
            return Response(403, None, wire + ["< 403 Forbidden", "< x-block-reason: request rate"])
        # 0.1 s of slack absorbs scheduler jitter on a busy machine.
        if h.fault == "rate_limit" and gap < h.min_gap - 0.1:
            self.strikes[h.name] += 1
            if self.strikes[h.name] >= 5:
                self.banned.add(h.name)
            return Response(429, None, wire + ["< 429 Too Many Requests", "< retry-after: 2"])
        if h.fault == "server_error" and n % 3 == 0 and seen < 3:
            return Response(503, None, wire + ["< 503 Service Unavailable", "< server: upstream connect error"])
        if h.fault == "login_expired" and n >= 2:
            return Response(302, None, wire + ["< 302 Found", "< location: /login?reason=session_expired",
                                               "< set-cookie: sid=; Max-Age=0"])
        if h.fault == "js_render" and not render:
            shell = '< body: <div id="root"></div><script src="/app.js"></script>'
            return Response(200, {}, wire + ["< 200 OK", shell])
        rec = company(h, n)
        if h.fault == "layout_change" and n >= 3:
            rec = {"id": rec["id"], "name": rec["name"], "location_label": rec["city"], "industry": rec["industry"]}
            return Response(200, rec, wire + ["< 200 OK", "< body: fields id, name, location_label, industry"])
        return Response(200, rec, wire + ["< 200 OK", "< body: fields " + ", ".join(rec)])
