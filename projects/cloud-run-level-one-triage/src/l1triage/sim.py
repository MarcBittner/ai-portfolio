"""Synthetic request telemetry for a fictional telehealth platform on Cloud Run."""

from __future__ import annotations

import random
from dataclasses import dataclass
from functools import lru_cache

MINUTES = 360
PER_MINUTE = 60


@dataclass(frozen=True)
class Request:
    minute: int
    ms: float
    status: int
    cold: bool
    revision: str
    firestore_ms: float
    denied: bool


@dataclass(frozen=True)
class Scenario:
    key: str
    title: str
    alert: str
    service: str
    patient_facing: bool
    slo_ms: int
    onset: int
    length: int
    faults: dict
    events: tuple = ()
    logs: tuple = ()
    truth: str = ""


def _s(key, title, alert, service, slo_ms, onset, length, faults, truth, events=(), logs=(), patient_facing=True):
    return Scenario(key, title, alert, service, patient_facing, slo_ms, onset, length, faults, events, logs, truth)


SCENARIOS = {s.key: s for s in (
    _s("cold", "Patients wait to join video visits", "Slack: visit-join latency is high", "visit-join", 2000, 270, 90,
       {"cold": 0.2}, "cold_start",
       logs=("INFO  Starting new instance. Reason: AUTOSCALING (min instances: 0)",
             "INFO  Default STARTUP TCP probe succeeded after 4.6s")),
    _s("deploy", "Refill requests are failing", "Uptime check: refill-api 5xx", "refill-api", 1500, 290, 70,
       {"deploy_errors": 0.25}, "bad_revision",
       events=((286, "deploy", "revision refill-api-00042 took 100% of traffic"),),
       logs=("ERROR TypeError: Cannot read properties of undefined (reading 'pharmacyId')",)),
    _s("firestore", "Care team inbox is crawling", "Slack: clinicians report a slow inbox", "care-inbox", 1200, 270, 90,
       {"firestore": 0.18}, "firestore_contention", patient_facing=False,
       logs=("WARN  10 ABORTED: Too much contention on these documents. Please try again.",)),
    _s("secret", "New patients cannot submit intake forms", "Uptime check: intake-api 5xx", "intake-api", 1500, 295, 65,
       {"denied": 0.6}, "secret_access",
       events=((292, "secret", "secret pharmacy-api-key rotated to version 7"),),
       logs=("ERROR 7 PERMISSION_DENIED: Permission 'secretmanager.versions.access' denied",)),
    _s("blip", "Three-minute error spike, already over", "Slack: errors on visit-join", "visit-join", 2000, 337, 3,
       {"errors": 0.3}, "no_page",
       logs=("ERROR upstream connect error: connection reset",)),
    _s("unclear", "A deploy and a database slowdown at once", "Uptime check: refill-api degraded", "refill-api", 1500, 290, 70,
       {"deploy_errors": 0.12, "firestore": 0.12}, "unsure",
       events=((287, "deploy", "revision refill-api-00043 took 100% of traffic"),),
       logs=("ERROR TypeError: Cannot read properties of undefined (reading 'dose')",
             "WARN  10 ABORTED: Too much contention on these documents. Please try again.")),
)}


@lru_cache(maxsize=64)
def requests_for(key: str, seed: int = 0) -> tuple[Request, ...]:
    sc = SCENARIOS[key]
    rng = random.Random(f"{key}:{seed}")
    deploy_at = next((m for m, kind, _ in sc.events if kind == "deploy"), None)
    scale = 1.0 if seed == 0 else rng.uniform(0.85, 1.2)
    out = []
    for minute in range(MINUTES):
        live = sc.onset <= minute < sc.onset + sc.length
        revision = "new" if deploy_at is not None and minute >= deploy_at else "previous"
        for _ in range(PER_MINUTE):
            ms = rng.lognormvariate(5.4, 0.35)
            fs = ms * rng.uniform(0.2, 0.4)
            status, denied = 200, False
            cold = rng.random() < 0.003
            if cold:
                ms += rng.uniform(3500, 5500)
            if rng.random() < 0.001:
                status = 500
            if live:
                draw = rng.random()
                floor = 0.0
                for fault, rate in sc.faults.items():
                    if floor <= draw < floor + rate * scale:
                        if fault == "cold":
                            cold, ms = True, ms + rng.uniform(3500, 5500)
                        elif fault == "firestore":
                            extra = rng.uniform(1800, 4000)
                            ms, fs = ms + extra, fs + extra
                        elif fault == "denied":
                            status, denied = 500, True
                        else:
                            status = 500
                    floor += rate * scale
            out.append(Request(minute, ms, status, cold, revision, fs, denied))
    return tuple(out)
