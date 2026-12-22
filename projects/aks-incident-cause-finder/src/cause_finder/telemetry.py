"""Invented, seeded telemetry for three incidents on an AKS cluster.

Each scenario injects one fault. The analyzer only ever sees the returned
Window (metrics, log volume, change events), never the scenario's fault.
"""

import random
from dataclasses import dataclass, field

MINUTES = 240
START_HOUR = 12
SERVICES = ("transfer-api", "link-api", "quote-service", "webhook-worker")

LOG_BYTES = 6000


@dataclass
class Change:
    minute: int
    service: str
    kind: str
    version: str
    summary: str
    diff: str


@dataclass
class Point:
    requests: int
    errors: int
    p95_ms: float
    cpu_pct: float
    throttled_pct: float
    replicas: int
    max_replicas: int
    dependency_ms: float
    new_version_requests: int = 0
    new_version_errors: int = 0
    log_lines: dict[str, int] = field(default_factory=dict)


@dataclass
class Window:
    series: dict[str, list[Point]]
    changes: list[Change]


@dataclass(frozen=True)
class Scenario:
    id: str
    title: str
    service: str
    fault: str
    seed: int


SCENARIOS = {
    s.id: s
    for s in (
        Scenario("transfers-failing", "Transfers are failing", "transfer-api",
                 "deploy", 11),
        Scenario("log-bill", "Log Analytics bill jumped", "link-api", "logging", 23),
        Scenario("slow-quotes", "Quotes are slow", "quote-service", "load", 37),
    )
}

BASE = {
    "transfer-api": (900, 140.0, 4, 8, 210.0),
    "link-api": (600, 110.0, 3, 6, 180.0),
    "quote-service": (1200, 90.0, 4, 8, 60.0),
    "webhook-worker": (400, 200.0, 2, 5, 90.0),
}

TEMPLATES = {
    "transfer-api": {"transfer accepted {id}": 1.0, "exchange call ok {ms}": 1.0},
    "link-api": {"link token issued {id}": 1.0, "request finished {status}": 1.0},
    "quote-service": {"quote served {pair}": 1.0, "rate cache hit {pair}": 0.6},
    "webhook-worker": {"webhook delivered {id}": 1.0},
}

DEPLOY_MINUTE = 150
CANARY_SHARE = 0.1


def clock(minute: int) -> str:
    return f"{START_HOUR + minute // 60:02d}:{minute % 60:02d}"


def _changes(fault: str) -> list[Change]:
    quiet = Change(
        40, "webhook-worker", "deploy", "3.7.1",
        "Bump retry backoff for webhook delivery",
        "- backoff_seconds = 2\n+ backoff_seconds = 4",
    )
    if fault == "deploy":
        return [quiet, Change(
            DEPLOY_MINUTE, "transfer-api", "deploy", "2.41.0",
            "Fail fast on slow exchange calls",
            "- exchange_timeout_seconds = 10\n+ exchange_timeout_seconds = 0.25",
        )]
    if fault == "logging":
        return [quiet, Change(
            DEPLOY_MINUTE, "link-api", "deploy", "1.18.0",
            "Add debugging for a partner sign-in problem",
            '- logging.getLogger("oauth").setLevel(logging.WARNING)\n'
            '+ logging.getLogger("oauth").setLevel(logging.DEBUG)',
        )]
    return [quiet, Change(
        DEPLOY_MINUTE - 4, "webhook-worker", "deploy", "3.8.0",
        "Add delivery attempt counter",
        "+ attempts_total.inc()",
    )]


def generate(scenario_id: str, *, fixed: bool = False, seed: int | None = None) -> Window:
    """Build the 4 hour window; `fixed` replays it with the lasting fix in place."""
    sc = SCENARIOS[scenario_id]
    rng = random.Random(sc.seed if seed is None else seed)
    series: dict[str, list[Point]] = {}
    for svc in SERVICES:
        rps, p95, reps, max_reps, dep = BASE[svc]
        points = []
        for m in range(MINUTES):
            hit = svc == sc.service and m >= DEPLOY_MINUTE
            requests = int(rps * rng.uniform(0.92, 1.08))
            latency = p95 * rng.uniform(0.93, 1.07)
            cpu = rng.uniform(38, 48)
            throttled = rng.uniform(0, 2)
            replicas, ceiling = reps, max_reps
            error_rate = rng.uniform(0.0006, 0.002)
            new_req = new_err = 0
            lines = {t: int(requests * w) for t, w in TEMPLATES[svc].items()}

            if sc.fault == "deploy" and hit:
                ramp = min(1.0, (m - DEPLOY_MINUTE + 1) / 12)
                if fixed:
                    # the canary gate holds at 10% and rolls back after 5 minutes
                    ramp = CANARY_SHARE if m < DEPLOY_MINUTE + 5 else 0.0
                new_req = int(requests * ramp)
                new_err = int(new_req * rng.uniform(0.16, 0.2))
                old_err = int((requests - new_req) * error_rate)
                errors = new_err + old_err
                if new_err:
                    lines["exchange call timed out after {s}"] = new_err
            else:
                errors = int(requests * error_rate)

            if sc.fault == "logging" and hit and not fixed:
                lines["oauth state dump {payload}"] = int(requests * 14)

            if sc.fault == "load" and svc == sc.service and 140 <= m < 225:
                surge = min(1.0, (m - 139) / 10)
                requests = int(requests * (1 + 1.9 * surge))
                wanted = round(reps * (1 + 1.9 * surge))
                ceiling = 16 if fixed else max_reps
                replicas = min(wanted, ceiling)
                pressure = wanted / replicas
                cpu = min(100.0, cpu * pressure * 1.5 if pressure > 1 else cpu + 8)
                if pressure > 1.05:
                    throttled = rng.uniform(35, 55) * min(1.0, pressure - 1 + 0.4)
                    latency *= 1 + 7 * (pressure - 1)
                    errors = int(requests * 0.004 * (pressure - 1) * 2)
                else:
                    errors = int(requests * error_rate)
                lines = {t: int(requests * w) for t, w in TEMPLATES[svc].items()}

            points.append(Point(
                requests=requests, errors=errors, p95_ms=round(latency, 1),
                cpu_pct=round(cpu, 1), throttled_pct=round(throttled, 1),
                replicas=replicas, max_replicas=ceiling,
                dependency_ms=round(dep * rng.uniform(0.94, 1.06), 1),
                new_version_requests=new_req, new_version_errors=new_err,
                log_lines=lines,
            ))
        series[svc] = points
    changes = _changes(sc.fault)
    return Window(series=series, changes=changes)
