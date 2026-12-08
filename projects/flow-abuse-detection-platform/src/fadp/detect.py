"""Per-host detectors over sampled flow records. Every estimate is the sampled value scaled by N."""
from __future__ import annotations

import cmath
import math
from collections import defaultdict
from functools import lru_cache
from typing import Any

from .generate import ACK_FLOW, AMP_PORTS, MAIL_PORTS, SYN_ONLY, WELL_KNOWN, WINDOW, build

FLAG_AT = 0.4
CLASSES = ("scan", "c2", "spam", "proxy", "ddos")
BREACH_BPS = 5e8
SYN_PPS = 1e5


def ramp(x: float, lo: float, hi: float) -> float:
    return 0.0 if hi == lo else max(0.0, min(1.0, (x - lo) / (hi - lo)))


def _mins(ts: list[int]) -> float:
    return max(1.0, (max(ts) - min(ts)) / 60) if ts else 1.0


def best_period(ts: list[int]) -> tuple[float, float]:
    """Rayleigh phase concentration over candidate periods: R near 1 means arrivals sit on one lattice."""
    best, period = 0.0, 0.0
    for k in range(20, 721):
        t = k / 4
        r = abs(sum(cmath.exp(2j * math.pi * x / t) for x in ts)) / len(ts)
        if r > best + 1e-9:
            best, period = r, t
    for k in range(20, int(period * 4)):
        t = k / 4
        if abs(sum(cmath.exp(2j * math.pi * x / t) for x in ts)) / len(ts) >= 0.95 * best:
            return best, t
    return best, period


class View:
    """Flow indexes per tenant host; evidence ids are positions in the sorted record list."""

    def __init__(self, est: dict[str, Any]):
        self.est = est
        self.n = est["n"]
        self.out: dict[str, list[int]] = defaultdict(list)
        self.inn: dict[str, list[int]] = defaultdict(list)
        hosts = est["hosts"]
        for i, f in enumerate(est["flows"]):
            if f.src in hosts:
                self.out[f.src].append(i)
            if f.dst in hosts:
                self.inn[f.dst].append(i)

    def fl(self, i: int):
        return self.est["flows"][i]


def d_scan(v: View, ip: str) -> dict | None:
    idx = [i for i in v.out[ip] if v.fl(i).proto == "tcp" and v.fl(i).flags == SYN_ONLY]
    if len(idx) < 6:
        return None
    fs = [v.fl(i) for i in idx]
    per_min = sum(f.pkts for f in fs) * v.n / _mins([f.ts for f in fs])
    div = len({f.dst for f in fs}) / len(fs)
    score = 0.55 * ramp(math.log10(per_min), 1.7, 3.5) + 0.25 * ramp(div, 0.5, 0.9) + 0.2 * ramp(len(fs), 6, 30)
    return {"cls": "scan", "raw": score, "evidence": idx[:6],
            "features": {"syn_only_probes_per_min_est": round(per_min), "distinct_targets_ratio": round(div, 2),
                         "sampled_records": len(fs), "top_dst_port": max({f.dport for f in fs}, key=[f.dport for f in fs].count)}}


def d_c2(v: View, ip: str) -> dict | None:
    feed, good = v.est["intel"]["c2_feed"], v.est["intel"]["known_good"]
    groups: dict[tuple[str, int], list[int]] = defaultdict(list)
    for i in v.out[ip]:
        f = v.fl(i)
        if f.proto == "tcp" and f.sport >= 32768 > f.dport:
            groups[(f.dst, f.dport)].append(i)
    best: dict | None = None
    for (dst, dport), idx in groups.items():
        ts = [v.fl(i).ts for i in idx]
        hit = dst in feed
        if len(idx) < 10 and not (hit and len(idx) >= 2):
            continue
        r, period = best_period(ts) if len(idx) >= 12 else (0.0, 0.0)
        if len(idx) * r * r < 14:
            r = 0.0
        score = 0.6 * ramp(r, 0.6, 0.9) + 0.05 * ramp(len(idx), 10, 30) + (0.75 if hit else 0.0)
        score = min(0.97, score)
        if best is None or score > best["raw"]:
            best = {"cls": "c2", "raw": score, "evidence": idx[:6], "dst": dst, "known_good_dst": dst in good,
                    "features": {"destination": f"{dst}:{dport}", "period_s_est": round(period, 1), "phase_concentration": round(r, 2),
                                 "sampled_records": len(idx), "threat_feed_hit": hit}}
    return best


def d_spam(v: View, ip: str) -> dict | None:
    idx = [i for i in v.out[ip] if v.fl(i).proto == "tcp" and v.fl(i).dport in MAIL_PORTS and v.fl(i).sport >= 32768]
    if len(idx) < 10:
        return None
    fs = [v.fl(i) for i in idx]
    sessions_min = sum(f.pkts for f in fs) * v.n / 10 / _mins([f.ts for f in fs])
    div = len({f.dst for f in fs}) / len(fs)
    complaints = v.est["intel"]["complaints"].get(ip, 0)
    score = 0.45 * ramp(math.log10(max(sessions_min, 1)), 1.3, 2.6) + 0.3 * ramp(div, 0.35, 0.85) + 0.25 * ramp(complaints, 0, 10)
    return {"cls": "spam", "raw": score, "evidence": idx[:6],
            "features": {"smtp_sessions_per_min_est": round(sessions_min), "distinct_mx_ratio": round(div, 2),
                         "complaints_30d": complaints, "sampled_records": len(fs)}}


def d_proxy(v: View, ip: str) -> dict | None:
    inb = [i for i in v.inn[ip] if v.fl(i).dport < 32768 <= v.fl(i).sport and v.fl(i).dport not in WELL_KNOWN]
    outb = [i for i in v.out[ip] if v.fl(i).sport >= 32768 > v.fl(i).dport]
    if len(inb) < 10 or len(outb) < 10:
        return None
    fanin, fanout = len({v.fl(i).src for i in inb}), len({v.fl(i).dst for i in outb})
    all_in = sum(v.fl(i).bytes for i in v.inn[ip])
    all_out = sum(v.fl(i).bytes for i in v.out[ip])
    ratio = all_in / all_out if all_out else 0.0
    sym = 1.0 if 0.6 <= ratio <= 1.7 else 0.0
    prof = v.est["hosts"][ip]
    score = (0.3 * ramp(fanin, 15, 100) + 0.3 * ramp(fanout, 15, 100) + 0.25 * sym
             + 0.1 * (prof["age_days"] < 30) + 0.1 * (v.est["intel"]["complaints"].get(ip, 0) > 0))
    return {"cls": "proxy", "raw": score, "evidence": (inb[:3] + outb[:3]),
            "features": {"inbound_clients_non_std_port": fanin, "outbound_targets_initiated": fanout,
                         "in_out_byte_ratio": round(ratio, 2), "relay_port": max({v.fl(i).dport for i in inb}, key=[v.fl(i).dport for i in inb].count)}}


def minute_bps(v: View, ip: str, pick) -> list[float]:
    m = [0.0] * (WINDOW // 60)
    for i in v.inn[ip]:
        f = v.fl(i)
        if pick(f):
            m[min(f.ts // 60, len(m) - 1)] += f.bytes * v.n * 8 / 60
    return m


def d_ddos(v: View, ip: str) -> dict | None:
    amp = minute_bps(v, ip, lambda f: f.proto == "udp" and f.sport in AMP_PORTS)
    syn_pps = [0.0] * (WINDOW // 60)
    for i in v.inn[ip]:
        f = v.fl(i)
        if f.proto == "tcp" and f.flags == SYN_ONLY:
            syn_pps[min(f.ts // 60, len(syn_pps) - 1)] += f.pkts * v.n / 60
    peak_amp, peak_syn = max(amp), max(syn_pps)
    if peak_amp < BREACH_BPS / 5 and peak_syn < SYN_PPS / 5:
        return None
    if peak_amp >= peak_syn * 1e3:
        sub, evid = "amplification", [i for i in v.inn[ip] if v.fl(i).proto == "udp" and v.fl(i).sport in AMP_PORTS]
        first = next((m for m, x in enumerate(amp) if x >= BREACH_BPS), None)
        mag = ramp(math.log10(max(peak_amp, 1)), 8.5, 9.7)
        srcs = len({v.fl(i).src for i in evid})
        feats = {"subtype": sub, "peak_gbps_est": round(peak_amp / 1e9, 2), "reflector_sources": srcs,
                 "source_port": max({v.fl(i).sport for i in evid}, key=[v.fl(i).sport for i in evid].count)}
        total = sum(v.fl(i).bytes for i in v.inn[ip])
        frac = sum(v.fl(i).bytes for i in evid) / total if total else 0
        score = 0.5 * mag + 0.3 * ramp(frac, 0.5, 0.9) + 0.2 * ramp(srcs, 20, 100)
    else:
        sub, evid = "syn-flood", [i for i in v.inn[ip] if v.fl(i).flags == SYN_ONLY and v.fl(i).proto == "tcp"]
        first = next((m for m, x in enumerate(syn_pps) if x >= SYN_PPS), None)
        srcs = len({v.fl(i).src for i in evid})
        total = len(v.inn[ip])
        frac = len(evid) / total if total else 0
        score = 0.5 * ramp(math.log10(max(peak_syn, 1)), 4.7, 6.0) + 0.3 * ramp(frac, 0.5, 0.9) + 0.2 * ramp(srcs, 20, 100)
        feats = {"subtype": sub, "peak_kpps_est": round(peak_syn / 1e3), "distinct_sources": srcs, "syn_only_share": round(frac, 2)}
    feats["first_breach_minute"] = first
    return {"cls": "ddos", "raw": score, "evidence": evid[:6], "features": feats, "detected_at_s": None if first is None else (first + 1) * 60}


def enrich(v: View, ip: str, d: dict) -> tuple[float, str | None]:
    p, intel = v.est["hosts"][ip], v.est["intel"]
    note = None
    mult = 1.0
    if d["cls"] == "scan" and p["authorized_scanner"]:
        mult, note = 0.25, "registered authorized scanner in the Trust & Safety registry"
    elif d["cls"] == "spam" and p["verified_sender"] and p["age_days"] > 180 and intel["complaints"].get(ip, 0) == 0:
        mult, note = 0.3, "verified sender domain, account older than 180 days, no complaints"
    elif d["cls"] == "proxy" and p["registered_vpn"]:
        mult, note = 0.3, "registered VPN service"
    elif d["cls"] == "c2" and d.get("known_good_dst") and not d["features"]["threat_feed_hit"]:
        mult, note = 0.2, "destination is a known SaaS endpoint (periodic by design)"
    return d["raw"] * mult, note


@lru_cache(maxsize=12)
def _view(seed: int, n: int) -> View:
    return View(build(seed, n))


@lru_cache(maxsize=48)
def detect_all(seed: int = 0, n: int = 100, enrichment: bool = True) -> dict[str, list[dict]]:
    v = _view(seed, n)
    out: dict[str, list[dict]] = {}
    for ip in v.est["hosts"]:
        ds = []
        for fn in (d_scan, d_c2, d_spam, d_proxy, d_ddos):
            d = fn(v, ip)
            if d is None or d["raw"] < 0.15:
                continue
            d["raw"] = min(1.0, d["raw"])
            score, note = enrich(v, ip, d) if enrichment else (d["raw"], None)
            ds.append({**d, "score": round(score, 3), "raw": round(d["raw"], 3), "suppressed_by": note if note and score < d["raw"] else None})
        if ds:
            out[ip] = sorted(ds, key=lambda x: -x["score"])
    return out


def view(seed: int, n: int) -> View:
    return _view(seed, n)


def naive_bps_hosts(seed: int, n: int) -> list[str]:
    v = _view(seed, n)
    return [ip for ip in v.est["hosts"] if max(minute_bps(v, ip, lambda f: True)) >= BREACH_BPS]


__all__ = ["ACK_FLOW", "CLASSES", "FLAG_AT", "detect_all", "naive_bps_hosts", "view"]
