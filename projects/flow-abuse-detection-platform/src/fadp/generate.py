"""Synthetic sampled flow telemetry for a fictional cloud provider.

Every number is generated, then packet-sampled 1-in-N the way an exporter would, so detectors must
scale by N and live with the records sampling loses. Truth labels stay server-side for the eval.
"""
from __future__ import annotations

import math
import random
from functools import lru_cache
from typing import Any, NamedTuple

WINDOW = 3600
EGRESS = [f"edge-{c}{i}" for c in ("ams", "nyc", "sgp", "fra", "lax", "syd") for i in (1, 2)]
AMP_PORTS = {19, 53, 123, 161, 389, 1900, 11211}
WELL_KNOWN = {22, 25, 53, 80, 110, 143, 443, 465, 587, 993, 995}
MAIL_PORTS = {25, 465, 587}
ACK_FLOW, SYN_ONLY = 27, 2


class Flow(NamedTuple):
    ts: int
    src: str
    dst: str
    sport: int
    dport: int
    proto: str
    pkts: int
    bytes: int
    flags: int
    egress: str


def poisson(rng: random.Random, lam: float) -> int:
    if lam <= 0:
        return 0
    if lam > 40:
        return max(0, round(rng.gauss(lam, math.sqrt(lam))))
    limit, k, p = math.exp(-lam), 0, 1.0
    while True:
        p *= rng.random()
        if p <= limit:
            return k
        k += 1


class Builder:
    def __init__(self, seed: int, n: int):
        self.rng = random.Random(f"fadp-{seed}")
        self.n = n
        self.flows: list[Flow] = []
        self.hosts: dict[str, dict[str, Any]] = {}
        self.truth: dict[str, dict[str, Any]] = {}
        self.c2_feed: set[str] = set()
        self.known_good: set[str] = set()
        self.complaints: dict[str, int] = {}
        self._tenant = 1000 + seed * 100
        self._next = 10
        self._pools: dict[str, list[str]] = {}

    def ext(self, pool: str, size: int) -> list[str]:
        if pool not in self._pools:
            self._pools[pool] = [f"198.{18 + self.rng.randrange(2)}.{self.rng.randrange(256)}.{self.rng.randrange(1, 255)}"
                                 for _ in range(size)]
        return self._pools[pool]

    def host(self, kind: str, cls: str = "benign", trap: str | None = None, **profile: Any) -> str:
        self._next += 1
        ip = f"203.0.113.{self._next}" if self._next < 250 else f"198.51.100.{self._next - 240}"
        self._tenant += self.rng.randrange(1, 9)
        base = {"tenant": f"t-{self._tenant}", "kind": kind, "age_days": self.rng.randrange(120, 1500), "verified_sender": False,
                "authorized_scanner": False, "registered_vpn": False, "critical_shared": False}
        self.hosts[ip] = {**base, **profile}
        self.truth[ip] = {"cls": cls, "trap": trap}
        return ip

    def egress_for(self, ip: str) -> list[str]:
        r = random.Random(ip)
        return r.sample(EGRESS, r.randrange(2, 5))

    def emit(self, ip: str, other: str, *, out: bool, ts: int, sport: int, dport: int, proto: str, true_pkts: float,
             bpp: int, flags: int, egress: str | None = None) -> None:
        pk = max(1, poisson(self.rng, true_pkts / self.n))
        e = egress or self.rng.choice(self.egress_for(ip))
        a, b = (ip, other) if out else (other, ip)
        self.flows.append(Flow(ts, a, b, sport, dport, proto, pk, pk * bpp, flags, e))

    def n_records(self, true_flows: float, true_pkts: float) -> int:
        return poisson(self.rng, true_flows * (1 - math.exp(-true_pkts / self.n)))

    def sessions(self, ip: str, peers: list[str], *, true_flows: float, pkts_out: float, pkts_in: float, bpp_out: int,
                 bpp_in: int, dport: int, outbound: bool, lo: int = 0, hi: int = WINDOW, flags: int = ACK_FLOW,
                 proto: str = "tcp", weights: list[float] | None = None) -> None:
        """One connection = a flow in each direction; the initiator's side is `outbound` (host opens it)."""
        for _ in range(self.n_records(true_flows, pkts_out)):
            peer = self.rng.choices(peers, weights)[0] if weights else self.rng.choice(peers)
            sp = self.rng.randrange(32768, 65000)
            self.emit(ip, peer, out=True, ts=self.rng.randrange(lo, hi), sport=sp if outbound else dport,
                      dport=dport if outbound else sp, proto=proto, true_pkts=pkts_out, bpp=bpp_out, flags=flags)
        for _ in range(self.n_records(true_flows, pkts_in)):
            peer = self.rng.choices(peers, weights)[0] if weights else self.rng.choice(peers)
            sp = self.rng.randrange(32768, 65000)
            self.emit(ip, peer, out=False, ts=self.rng.randrange(lo, hi), sport=dport if outbound else sp,
                      dport=sp if outbound else dport, proto=proto, true_pkts=pkts_in, bpp=bpp_in, flags=flags)


def _benign(b: Builder) -> None:
    r = b.rng
    clients = b.ext("clients", 500)
    zipf = [1 / (i + 1) ** 0.7 for i in range(len(clients))]
    for _ in range(9):
        ip = b.host("web")
        b.sessions(ip, clients, true_flows=r.uniform(2500, 4500), pkts_out=40, pkts_in=18, bpp_out=1100, bpp_in=120,
                   dport=443, outbound=False, weights=zipf)
    for _ in range(8):
        ip = b.host("api-client")
        b.sessions(ip, b.ext(f"api{ip}", 6), true_flows=r.uniform(800, 2000), pkts_out=22, pkts_in=30, bpp_out=300,
                   bpp_in=900, dport=443, outbound=True)
    for _ in range(4):
        ip = b.host("game-server")
        b.sessions(ip, clients, true_flows=2500, pkts_out=60, pkts_in=40, bpp_out=200, bpp_in=120, dport=27015,
                   outbound=False, proto="udp", flags=0)
    for _ in range(6):
        b.host("idle")
    resolver = b.host("dns-resolver", trap="dns-resolver")
    b.sessions(resolver, b.ext("auth", 900), true_flows=26000, pkts_out=2, pkts_in=2, bpp_out=90, bpp_in=300, dport=53,
               outbound=True, proto="udp", flags=0)
    crawler = b.host("crawler", trap="crawler")
    b.sessions(crawler, b.ext("sites", 1500), true_flows=7000, pkts_out=14, pkts_in=30, bpp_out=120, bpp_in=900,
               dport=443, outbound=True)
    mailer = b.host("newsletter", trap="verified-mailer", verified_sender=True, age_days=860)
    b.sessions(mailer, b.ext("mx-pop", 1200), true_flows=9000, pkts_out=14, pkts_in=9, bpp_out=900, bpp_in=90, dport=587,
               outbound=True)
    vpn = b.host("vpn-gateway", trap="registered-vpn", registered_vpn=True)
    b.sessions(vpn, b.ext("vpn-clients", 110), true_flows=2500, pkts_out=30, pkts_in=30, bpp_out=700, bpp_in=700,
               dport=1194, outbound=False, proto="udp", flags=0)
    b.sessions(vpn, b.ext("vpn-out", 160), true_flows=2500, pkts_out=30, pkts_in=30, bpp_out=700, bpp_in=700,
               dport=443, outbound=True)
    mon = b.host("monitoring-agent", trap="periodic-saas")
    saas = f"198.19.{b.rng.randrange(256)}.{b.rng.randrange(1, 255)}"
    b.known_good.add(saas)
    _beacons(b, mon, saas, 443, period=15, jitter=0.6, pkts=12, start=0)
    scanner = b.host("attack-surface-vendor", trap="authorized-scanner", authorized_scanner=True)
    _scan(b, scanner, rate=45, lo=300, hi=1800, dport=443)
    bulk = b.host("backup-ingest", trap="bulk-ingest")
    b.sessions(bulk, b.ext("partners", 60), true_flows=1500, pkts_out=4500, pkts_in=90000, bpp_out=60, bpp_in=1400,
               dport=443, outbound=False, lo=1200, hi=2400)


def _beacons(b: Builder, ip: str, dst: str, dport: int, period: float, jitter: float, pkts: int, start: int) -> None:
    t = float(start) + b.rng.uniform(0, period)
    while t < WINDOW:
        for out in (True, False):
            for _ in range(1 if b.n_records(1, pkts) else 0):
                sp = b.rng.randrange(32768, 65000)
                b.emit(ip, dst, out=out, ts=int(t + b.rng.gauss(0, jitter)) % WINDOW, sport=sp if out else dport,
                       dport=dport if out else sp, proto="tcp", true_pkts=pkts, bpp=140 if out else 220, flags=ACK_FLOW)
        t += period


def _scan(b: Builder, ip: str, rate: float, lo: int, hi: int, dport: int | None) -> None:
    for _ in range(b.n_records(rate * (hi - lo), 1)):
        dst = f"198.{18 + b.rng.randrange(2)}.{b.rng.randrange(256)}.{b.rng.randrange(1, 255)}"
        dp = dport or b.rng.choice([22, 23, 445, 3389, 8080, 5900])
        b.emit(ip, dst, out=True, ts=b.rng.randrange(lo, hi), sport=b.rng.randrange(1024, 65000), dport=dp, proto="tcp",
               true_pkts=1, bpp=44, flags=SYN_ONLY)


def _abuse(b: Builder) -> None:
    r = b.rng
    s1 = b.host("vm", "scan", acct=1, age_days=6)
    _scan(b, s1, rate=60, lo=r.randrange(300, 900), hi=3300, dport=r.choice([22, 445]))
    s2 = b.host("vm", "scan", age_days=40)
    _scan(b, s2, rate=1.2, lo=200, hi=3500, dport=22)
    c_a, c_b, c_c = (b.host("vm", "c2", age_days=r.randrange(5, 60)) for _ in range(3))
    for ip, period, jit, port, pk, feed in ((c_a, 17, 0.8, 443, 12, True), (c_b, 25, 1.2, 8443, 14, False), (c_c, 90, 2.0, 443, 12, True)):
        dst = f"198.{18 + r.randrange(2)}.{r.randrange(256)}.{r.randrange(1, 255)}"
        if feed:
            b.c2_feed.add(dst)
        _beacons(b, ip, dst, port, period, jit, pk, start=r.randrange(0, 600))
        b.sessions(ip, b.ext("clients", 500), true_flows=400, pkts_out=20, pkts_in=15, bpp_out=300, bpp_in=300, dport=443,
                   outbound=True)
    sp = b.host("vm", "spam", age_days=3, complaints=0)
    b.sessions(sp, b.ext(f"spam{sp}", 6000), true_flows=22000, pkts_out=8, pkts_in=6, bpp_out=420, bpp_in=80, dport=25,
               outbound=True, lo=400, hi=3400)
    b.complaints[sp] = 61
    sp2 = b.host("vm", "spam", age_days=30)
    b.sessions(sp2, b.ext(f"spam{sp2}", 3000), true_flows=7000, pkts_out=8, pkts_in=6, bpp_out=420, bpp_in=80, dport=587,
               outbound=True, lo=1500, hi=3500)
    b.complaints[sp2] = 9
    px = b.host("vm", "proxy", age_days=11)
    res = b.ext("residential", 420)
    out_dst = b.ext("px-out", 500)
    b.sessions(px, res, true_flows=6000, pkts_out=26, pkts_in=26, bpp_out=800, bpp_in=800, dport=1080, outbound=False,
               lo=600, hi=3400)
    b.sessions(px, out_dst, true_flows=6000, pkts_out=26, pkts_in=26, bpp_out=800, bpp_in=800, dport=443, outbound=True,
               lo=600, hi=3400)
    b.complaints[px] = 4

    v1 = b.host("vm", "ddos", "amplification", age_days=400)
    t0 = r.randrange(900, 1300)
    refl = b.ext("ntp-refl", 150)
    for m in range(t0 // 60, t0 // 60 + 20):
        ramp = min(1.0, (m - t0 // 60 + 1) / 3)
        for src in refl:
            b.emit(v1, src, out=False, ts=m * 60 + r.randrange(60), sport=123, dport=r.randrange(1024, 65000), proto="udp",
                   true_pkts=ramp * 320_000, bpp=468, flags=0)
    v2 = b.host("shared-dns", "ddos", "syn-flood", critical_shared=True, age_days=1400)
    t1 = r.randrange(2000, 2300)
    spoof = b.ext("spoofed", 300)
    for m in range(t1 // 60, t1 // 60 + 12):
        for src in spoof:
            b.emit(v2, src, out=False, ts=m * 60 + r.randrange(60), sport=r.randrange(1024, 65000), dport=53, proto="tcp",
                   true_pkts=60_000, bpp=60, flags=SYN_ONLY)
    for v in (v1, v2):
        b.truth[v]["start"] = (t0 if v == v1 else t1)


@lru_cache(maxsize=12)
def build(seed: int = 0, n: int = 100) -> dict[str, Any]:
    b = Builder(seed, n)
    _benign(b)
    _abuse(b)
    b.flows.sort(key=lambda f: f.ts)
    return {"seed": seed, "n": n, "flows": b.flows, "hosts": b.hosts, "truth": b.truth,
            "intel": {"c2_feed": b.c2_feed, "known_good": b.known_good, "complaints": b.complaints}}


def summary(est: dict[str, Any]) -> dict[str, Any]:
    return {"seed": est["seed"], "sampling": f"1:{est['n']}", "records": len(est["flows"]), "hosts": len(est["hosts"]),
            "egress_points": len({f.egress for f in est["flows"]}), "window_minutes": WINDOW // 60}
