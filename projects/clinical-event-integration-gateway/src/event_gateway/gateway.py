"""Signed-webhook gateway with idempotency, retry/backoff, circuit breaker and a dead-letter queue.

The clock is simulated so every run is reproducible and nothing sleeps.
"""
from __future__ import annotations

import json
import statistics
from dataclasses import dataclass, field

from . import signing

SECRET = "whsec_demo_clinic"
MODES = {
    "healthy": "CRM answers in ~40 ms",
    "flaky": "CRM returns 503 on the first two tries of every third event",
    "slow": "CRM answers in 900 ms, past the 400 ms timeout",
    "outage": "CRM is down: 503 on every call",
}
TIMEOUT_MS = 400
BACKOFF_MS = (0, 200, 800)
BREAKER_OPEN_AFTER = 4
BREAKER_COOLDOWN_MS = 5000
KINDS = ("appointment.booked", "appointment.cancelled", "referral.received", "lab.result.ready")


@dataclass
class Trace:
    t: int
    event_id: str
    step: str
    detail: str

    def dict(self) -> dict:
        return {"t": self.t, "event_id": self.event_id, "step": self.step, "detail": self.detail}


@dataclass
class Result:
    traces: list[Trace] = field(default_factory=list)
    applied: dict[str, int] = field(default_factory=dict)
    dead: list[str] = field(default_factory=list)
    rejected: list[str] = field(default_factory=list)
    duplicates: int = 0
    latencies: list[int] = field(default_factory=list)
    breaker_opened: int = 0

    def summary(self, sent: int) -> dict:
        lat = sorted(self.latencies)
        p = lambda q: lat[min(len(lat) - 1, int(q * len(lat)))] if lat else 0  # noqa: E731
        return {
            "sent": sent, "applied": len(self.applied), "double_applied": sum(1 for v in self.applied.values() if v > 1),
            "duplicates_dropped": self.duplicates, "rejected": len(self.rejected), "dead_lettered": len(self.dead),
            "breaker_opened": self.breaker_opened, "p50_ms": p(0.5), "p95_ms": p(0.95),
            "mean_ms": int(statistics.mean(lat)) if lat else 0,
        }


def make_events(n: int, duplicates: int = 0, bad_signature: int = 0) -> list[dict]:
    out = []
    for i in range(n):
        body = json.dumps({"id": f"evt_{i:03d}", "kind": KINDS[i % len(KINDS)], "patient_ref": f"P-{1000 + i}", "slot": f"2026-03-{1 + i % 28:02d}T09:00"},
                          separators=(",", ":"))
        ts = 1_800_000_000 + i
        out.append({"id": f"evt_{i:03d}", "ts": ts, "body": body, "sig": signing.sign(SECRET, ts, body)})
    for d in range(min(duplicates, n)):
        out.append(dict(out[d]))
    for b in range(min(bad_signature, n)):
        e = dict(out[n - 1 - b])
        e["sig"] = signing.sign("whsec_wrong", e["ts"], e["body"])
        e["id"] = e["id"] + "-forged"
        out.append(e)
    return out


class Downstream:
    def __init__(self, mode: str):
        self.mode = mode
        self.fail_counts: dict[str, int] = {}

    def call(self, event_id: str, index: int) -> tuple[int, int]:
        if self.mode == "healthy":
            return 200, 40
        if self.mode == "slow":
            return 200, 900
        if self.mode == "outage":
            return 503, 30
        if index % 3 == 0:
            n = self.fail_counts.get(event_id, 0)
            self.fail_counts[event_id] = n + 1
            if n < 2:
                return 503, 30
        return 200, 40


def write(res: Result, eid: str, idem_key: bool) -> None:
    if idem_key and eid in res.applied:
        return
    res.applied[eid] = res.applied.get(eid, 0) + 1


def run(events: list[dict], mode: str, breaker: bool = True, idempotent: bool = True, idem_key: bool = False) -> Result:
    if mode not in MODES:
        raise ValueError(f"unknown mode {mode}")
    res = Result()
    ds = Downstream(mode)
    clock = 0
    consec = 0
    open_until = -1
    seen: set[str] = set()
    for idx, ev in enumerate(events):
        eid = ev["id"]
        start = clock
        ok, why = signing.verify(SECRET, ev["sig"], ev["body"], ev["ts"])
        if not ok:
            res.rejected.append(eid)
            res.traces.append(Trace(clock, eid, "reject", f"401 {why}"))
            continue
        res.traces.append(Trace(clock, eid, "verified", "signature ok"))
        if idempotent and eid in seen:
            res.duplicates += 1
            res.traces.append(Trace(clock, eid, "dedupe", "already processed, acknowledged without side effect"))
            continue
        seen.add(eid)
        if breaker and clock < open_until:
            res.dead.append(eid)
            res.traces.append(Trace(clock, eid, "short-circuit", f"breaker open until t={open_until}, parked in dead-letter queue"))
            clock += 2
            res.latencies.append(clock - start)
            continue
        done = False
        for attempt, wait in enumerate(BACKOFF_MS, 1):
            clock += wait
            code, ms = ds.call(eid, idx)
            took = min(ms, TIMEOUT_MS)
            clock += took
            if ms > TIMEOUT_MS:
                code = 504
            res.traces.append(Trace(clock, eid, f"attempt {attempt}", f"CRM {code} in {took} ms" + (f" after {wait} ms backoff" if wait else "")))
            if code == 200:
                write(res, eid, idem_key)
                consec = 0
                done = True
                res.traces.append(Trace(clock, eid, "applied", "CRM record written"))
                break
            if ms > TIMEOUT_MS:
                write(res, eid, idem_key)
                res.traces.append(Trace(clock, eid, "side-effect", "CRM applied the write after our timeout"))
            consec += 1
            if breaker and consec >= BREAKER_OPEN_AFTER:
                open_until = clock + BREAKER_COOLDOWN_MS
                res.breaker_opened += 1
                res.traces.append(Trace(clock, eid, "breaker", f"{consec} consecutive failures: breaker open for {BREAKER_COOLDOWN_MS} ms"))
                consec = 0
                break
        if not done:
            res.dead.append(eid)
            res.traces.append(Trace(clock, eid, "dead-letter", "retries exhausted, parked for replay"))
        res.latencies.append(clock - start)
    return res
