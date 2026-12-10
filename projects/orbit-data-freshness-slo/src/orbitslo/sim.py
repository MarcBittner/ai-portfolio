"""Seeded three-day telemetry for a fictional radar network tracking objects in orbit. All data is synthetic."""

from __future__ import annotations

import random
from dataclasses import dataclass, field

from .slo import SLOS, Series

NOW = 4320
RPM = {"radar-ingest": 5200, "orbit-determination": 4800, "conjunction-alerts": 2400, "customer-api": 1500}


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
    backup_link_healthy: bool
    late_without_id: int
    late_total: int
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
    "bad-release": ("Orbit updates go stale after a release", "A new orbit-determination build rolled out minutes before the page.",
                    "orbit-determination", "bad_release"),
    "site-link": ("A radar site falls behind, with a harmless deploy nearby", "A deploy landed just before, but it is not the cause.",
                  "radar-ingest", "link_degraded"),
    "breakup-surge": ("A breakup event floods the pipeline",
                      "A satellite breaks apart, detections double and the workers fall behind. Some late observations have no id.",
                      "orbit-determination", "capacity"),
    "short-blip": ("A two-minute delay spike", "Looks alarming on a graph. Should it wake anyone?", "radar-ingest", "transient"),
    "unexplained": ("Collision warnings late with no visible cause", "No deploy, no link fault, no saturation.", "conjunction-alerts", "unknown"),
}


def build(key: str, seed: int = 7) -> Scenario:
    title, blurb, service, truth = SPECS[key]
    rng = random.Random(f"{key}:{seed}")
    onset = NOW - (rng.randint(20, 34) if truth != "transient" else rng.randint(9, 14))
    ratio = rng.uniform(55, 110) * SLOS[service].budget
    end = onset + 2 if truth == "transient" else NOW
    series = {name: _series(rng, name, [(onset, end, ratio)] if name == service else []) for name in SLOS}
    ev: list[Evidence] = []

    def add(kind: str, minute: int, text: str, **facts):
        ev.append(Evidence(f"E{len(ev) + 1}", kind, minute, f"{clock(minute)} {text}", facts))

    release = {"version": f"v{rng.randint(40, 60)}.{rng.randint(0, 9)}", "irreversible_migration": False}
    loss, backup_ok, workers, volume = rng.uniform(0.1, 0.4), True, rng.randint(35, 60), round(rng.uniform(0.95, 1.1), 2)
    no_id, late = 0, series[service].bad[onset:end]
    if truth == "bad_release":
        add("deploy", onset - rng.randint(2, 6), f"deploy {service} {release['version']} to EKS (canary 10% then 100%)", service=service)
        add("log", onset + 1, f"{service} {release['version']} pods: orbit fit not converging, each batch retried 5 times", from_release=True)
    elif truth == "link_degraded":
        add("deploy", onset - rng.randint(3, 9), f"deploy {service} {release['version']}: log format change", service=service)
        loss = rng.uniform(6, 14)
        add("log", onset + 1, f"{service}: uploads from radar-site-2 timing out on the primary link (30 s)", dependency="site-2-link")
    elif truth == "capacity":
        volume, workers = round(rng.uniform(1.9, 2.4), 2), rng.randint(98, 100)
        add("log", onset + 1, f"{service}: no free worker for new detections, queue lag growing", saturated=True)
        no_id = rng.randint(12, 40)
    elif truth == "unknown":
        add("log", onset + 2, f"{service}: alert held, covariance check failed for one object")
    else:
        add("log", onset, f"{service}: slow uploads in one availability zone, recovered after pod restart")
    add("metric", NOW - 1, f"radar-site-2 primary link packet loss {loss:.1f}%", link_loss_pct=round(loss, 1))
    add("metric", NOW - 1, f"radar-site-2 backup link {'passing' if backup_ok else 'failing'} its health check, loss 0.2%", backup_ok=backup_ok)
    add("metric", NOW - 1, f"orbit-fit worker pool {workers}% busy", workers_pct=workers)
    add("metric", NOW - 1, f"detection volume {volume}x the same hour last week", volume_x=volume)
    if truth != "bad_release":
        add("deploy", onset - rng.randint(200, 900), "terraform apply: tag change on the observability stack", service="observability")
    total_late = sum(late)
    return Scenario(key, title, blurb, service, truth, onset, series, ev, release, backup_ok,
                    min(no_id, total_late), total_late, seed)


def recovered(sc: Scenario, minutes: int = 30) -> Series:
    """The affected series with `minutes` of healthy traffic appended after a fix."""
    rng = random.Random(f"fix:{sc.key}:{sc.seed}")
    s = sc.series[sc.service]
    base = SLOS[sc.service].budget * 0.2
    total = [int(RPM[sc.service] * rng.uniform(0.92, 1.08)) for _ in range(minutes)]
    bad = [int(t * base) + (rng.random() < (t * base) % 1) for t in total]
    return Series(s.total + total, s.bad + bad)
