"""Seeded three-day telemetry for a fictional expense card platform on GKE. All data is synthetic."""

from __future__ import annotations

import random
from dataclasses import dataclass, field

from .slo import SLOS, Series

NOW = 4320
RPM = {"card-authorization": 3200, "reconciliation": 2100, "spend-controls": 2600, "accounting-export": 700}


@dataclass
class Evidence:
    id: str
    kind: str
    minute: int
    text: str
    facts: dict = field(default_factory=dict)


@dataclass
class Scenario:
    key: str
    title: str
    blurb: str
    service: str
    truth: str
    onset: int
    series: dict[str, Series]
    evidence: list[Evidence]
    release: dict
    processor_b_healthy: bool
    failed_without_key: int
    failed_total: int
    seed: int


def clock(minute: int) -> str:
    d = minute - NOW + 14 * 60 + 32
    return f"{d // 60 % 24:02d}:{d % 60:02d}"


def _series(rng: random.Random, service: str, faults: list[tuple[int, int, float]]) -> Series:
    base = SLOS[service].budget * 0.2
    total, bad = [], []
    for m in range(NOW):
        t = int(RPM[service] * rng.uniform(0.92, 1.08))
        ratio = base
        for start, end, r in faults:
            if start <= m < end:
                ratio = max(ratio, r)
        exact = t * ratio
        total.append(t)
        bad.append(int(exact) + (rng.random() < exact % 1))
    return Series(total, bad)


SPECS = {
    "matcher-stalled": ("Card transactions stop matching the ledger", "The API is up, but the books are drifting from the card network.",
                        "reconciliation", "matcher_stalled"),
    "bad-release": ("Authorization errors after a release", "A new build of card-authorization rolled out minutes before the page.",
                    "card-authorization", "bad_release"),
    "processor-outage": ("Processor timeouts with a harmless deploy nearby", "A deploy landed just before, but it is not the cause.",
                         "card-authorization", "processor_degraded"),
    "pool-exhaustion": ("Spend checks fail under a month-end spike", "Traffic doubled and the database pool ran out. Some failures have no idempotency key.",
                        "spend-controls", "capacity"),
    "short-blip": ("A two-minute error spike", "Looks alarming on a graph. Should it wake anyone?", "card-authorization", "transient"),
    "unexplained": ("Ledger amounts disagree with no visible cause", "No deploy, no dependency fault, no backlog.", "reconciliation", "unknown"),
}


def build(key: str, seed: int = 7) -> Scenario:
    title, blurb, service, truth = SPECS[key]
    rng = random.Random(f"{key}:{seed}")
    low, high = {"transient": (9, 14), "matcher_stalled": (40, 55)}.get(truth, (20, 34))
    onset = NOW - rng.randint(low, high)
    ratio = rng.uniform(55, 110) * SLOS[service].budget
    end = onset + 2 if truth == "transient" else NOW
    series = {name: _series(rng, name, [(onset, end, ratio)] if name == service else []) for name in SLOS}
    ev: list[Evidence] = []

    def add(kind: str, minute: int, text: str, **facts):
        ev.append(Evidence(f"E{len(ev) + 1}", kind, minute, f"{clock(minute)} {text}", facts))

    release = {"version": f"v{rng.randint(40, 60)}.{rng.randint(0, 9)}", "irreversible_migration": False}
    a_err, b_ok, pool, rps_x = rng.uniform(0.1, 0.4), True, rng.randint(35, 60), round(rng.uniform(0.95, 1.1), 2)
    no_key, failed = 0, series[service].bad[onset:end]
    backlog = rng.randint(3, 20)
    if truth == "bad_release":
        add("deploy", onset - rng.randint(2, 6), f"deploy {service} {release['version']} with helm upgrade on GKE (canary 10% then 100%)", service=service)
        add("log", onset + 1, f"{service} {release['version']} pods: NullPointer in 3DS response parser", from_release=True)
    elif truth == "processor_degraded":
        add("deploy", onset - rng.randint(3, 9), f"deploy {service} {release['version']}: copy change on decline messages", service=service)
        a_err = rng.uniform(6, 14)
        add("log", onset + 1, f"{service}: timeout waiting for processor-a (8 s)", dependency="processor-a")
    elif truth == "capacity":
        rps_x, pool = round(rng.uniform(1.9, 2.4), 2), rng.randint(98, 100)
        add("log", onset + 1, f"{service}: could not obtain database connection from pool within 2 s", pool=True)
        no_key = rng.randint(12, 40)
    elif truth == "matcher_stalled":
        add("log", onset + 1, "reconciliation-matcher: ack deadline exceeded, worker holding Pub/Sub messages without progress", stalled=True)
        backlog = (NOW - onset) * 60 - rng.randint(5, 50)
    elif truth == "unknown":
        add("log", onset + 2, f"{service}: ledger amount differs from the card network settlement record")
    else:
        add("log", onset, f"{service}: 503 from one availability zone, recovered after pod restart")
    add("metric", NOW - 1, f"processor-a error rate {a_err:.1f}%", processor_a_error_pct=round(a_err, 1))
    add("metric", NOW - 1, f"processor-b health check {'passing' if b_ok else 'failing'}, error rate 0.2%", processor_b_ok=b_ok)
    add("metric", NOW - 1, f"database connection pool {pool}% used", pool_pct=pool)
    add("metric", NOW - 1, f"request rate {rps_x}x the same hour last week", traffic_x=rps_x)
    add("metric", NOW - 1, f"Pub/Sub oldest unacked message on card-transactions is {backlog} s old", oldest_unacked_s=backlog)
    if truth != "bad_release":
        add("deploy", onset - rng.randint(200, 900), "terraform apply: tag change on the observability stack", service="observability")
    total_failed = sum(failed)
    return Scenario(key, title, blurb, service, truth, onset, series, ev, release, b_ok,
                    min(no_key, total_failed), total_failed, seed)


def recovered(sc: Scenario, minutes: int = 30) -> Series:
    """The affected series with `minutes` of healthy traffic appended after a fix."""
    rng = random.Random(f"fix:{sc.key}:{sc.seed}")
    s = sc.series[sc.service]
    base = SLOS[sc.service].budget * 0.2
    total = [int(RPM[sc.service] * rng.uniform(0.92, 1.08)) for _ in range(minutes)]
    bad = [int(t * base) + (rng.random() < (t * base) % 1) for t in total]
    return Series(s.total + total, s.bad + bad)
