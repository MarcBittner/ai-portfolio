"""Minute-by-minute simulation of a shared security event pipeline."""

from __future__ import annotations

from dataclasses import dataclass, field

FAULT_AT = 30
NOW = 60
HORIZON = 90
SILENT_AFTER = 10

# customer -> {source: thousand events per minute}
CUSTOMERS = {
    "Northwind Health": {"edr": 90, "identity": 40, "cloud": 30},
    "Bluefin Credit": {"edr": 60, "identity": 30, "cloud": 20},
    "Cobalt Freight": {"edr": 70, "firewall": 50},
    "Juniper Schools": {"edr": 40, "identity": 20},
    "Meridian Legal": {"edr": 35, "cloud": 15},
    "Atlas Foods": {"edr": 60, "firewall": 40},
}

PARSE_CAP = 900
DETECT_CAP = 850
DEDICATED_CAP = 1600


@dataclass(frozen=True)
class Spec:
    title: str
    blurb: str
    cause: str
    customer: str = ""
    source: str = ""


SPECS = {
    "flood": Spec("One customer floods the shared queue", "Endpoint telemetry from one customer jumps eightfold during an attack.",
                  "tenant_flood", "Cobalt Freight", "edr"),
    "parser": Spec("A parser release halves throughput", "A new parser build ships and every customer's detections slide behind.",
                   "parser_release"),
    "model": Spec("AI enrichment slows the detection stage", "Rules wait on a model call that has become slow.", "model_slow"),
    "silent": Spec("A log source goes quiet", "Lag looks perfect because nothing is arriving.", "silent_source", "Bluefin Credit", "identity"),
}

FIXES = {
    "isolate": "Move the noisy customer to its own consumer group",
    "rollback": "Roll the parser release back",
    "async": "Take AI enrichment out of the detection path",
    "reconnect": "Rotate the connector credential and backfill",
    "scale": "Double the parser replicas",
    "purge": "Purge the backlog",
}


@dataclass
class Run:
    lag: dict[str, list[float]] = field(default_factory=dict)
    silent: dict[str, list[int]] = field(default_factory=dict)
    unchecked: dict[str, float] = field(default_factory=dict)
    dropped: float = 0.0


def simulate(key: str, fix: str = "", fix_at: int = NOW, until: int = NOW) -> Run:
    spec = SPECS[key]
    run = Run(lag={c: [] for c in CUSTOMERS}, silent={c: [] for c in CUSTOMERS})
    backlog = {c: 0.0 for c in CUSTOMERS}
    quiet = {c: 0 for c in CUSTOMERS}
    missed = 0.0
    for minute in range(until + 1):
        faulty = minute >= FAULT_AT
        fixed = fix if fix and minute >= fix_at else ""
        arrive = {c: float(sum(s.values())) for c, s in CUSTOMERS.items()}
        if faulty and spec.cause == "tenant_flood":
            arrive[spec.customer] += CUSTOMERS[spec.customer][spec.source] * 13.6
        if faulty and spec.cause == "silent_source":
            rate = CUSTOMERS[spec.customer][spec.source]
            if fixed == "reconnect":
                backlog[spec.customer] += missed
                missed = 0.0
                quiet[spec.customer] = 0
            else:
                arrive[spec.customer] -= rate
                missed += rate
                quiet[spec.customer] += 1

        parse, detect = float(PARSE_CAP), float(DETECT_CAP)
        if faulty and spec.cause == "parser_release" and fixed != "rollback":
            parse = 300.0
        if faulty and spec.cause == "model_slow" and fixed != "async":
            detect = 350.0
        if fixed == "scale":
            parse *= 2
        if fixed == "purge" and minute == fix_at:
            run.dropped = sum(backlog.values())
            backlog = {c: 0.0 for c in CUSTOMERS}

        lanes = [(list(CUSTOMERS), min(parse, detect))]
        if fixed == "isolate" and spec.customer:
            lanes = [([c for c in CUSTOMERS if c != spec.customer], min(parse, detect)), ([spec.customer], float(DEDICATED_CAP))]
        for members, cap in lanes:
            demand = {c: backlog[c] + arrive[c] for c in members}
            total = sum(demand.values())
            share = min(1.0, cap / total) if total else 1.0
            for c in members:
                backlog[c] = demand[c] * (1 - share)
            lane_lag = sum(backlog[c] for c in members) / cap
            for c in members:
                run.lag[c].append(round(lane_lag, 1))
        for c in CUSTOMERS:
            run.silent[c].append(quiet[c])
    run.unchecked = {c: round(backlog[c] + (missed if c == spec.customer else 0)) for c in CUSTOMERS}
    return run
