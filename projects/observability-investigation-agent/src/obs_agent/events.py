"""Deterministic synthetic wide events, one dict per request span.

Each scenario is a 60-minute window: minutes 0-39 are the baseline, 40-59 the
incident window the alert fired on. A fault is injected into exactly one value of
one dimension (the stored ground truth), with confounders left random.
"""

from __future__ import annotations

import random
from dataclasses import dataclass

BASE_END = 2400
WINDOW_END = 3600
SERVICES = ("gateway", "checkout", "payments", "inventory", "search")
REGIONS = ("us-east", "us-west", "eu-west")
NODES = tuple(f"node-{i}" for i in range(1, 9))
ENDPOINTS = {
    "gateway": ("/v1/route",),
    "checkout": ("/cart/add", "/cart/pay", "/cart/view"),
    "payments": ("/charge", "/refund"),
    "inventory": ("/stock", "/reserve"),
    "search": ("/query", "/suggest"),
}
DOWNSTREAMS = ("none", "payments-gw", "inventory-db", "search-index")
GOOD_SHA, BAD_SHA = "a41c9e2", "c0ffee1"
GOOD_CFG, BAD_CFG = "cfg-16", "cfg-17"
CUSTOMERS = 400


@dataclass(frozen=True)
class Scenario:
    id: str
    title: str
    blurb: str
    alert_service: str
    alert_signal: str
    cause: str
    dimension: str | None
    value: str | None
    action: str | None
    guided: bool


SCENARIOS: dict[str, Scenario] = {s.id: s for s in (
    Scenario("bad-deploy", "Checkout errors after a rollout",
             "Error rate on checkout tripped its SLO burn alert 10 minutes ago.",
             "checkout", "error_rate", "bad_deploy", "deploy_sha", BAD_SHA,
             "rollback", True),
    Scenario("saturation", "Checkout latency climbing",
             "p95 latency on checkout is over its threshold and still rising.",
             "checkout", "p95", "saturation", "k8s_node", "node-7",
             "cordon_node", True),
    Scenario("dependency", "Payment calls timing out",
             "Error rate on checkout is up; nothing was deployed.",
             "checkout", "error_rate", "dependency_failure", "downstream",
             "payments-gw", "circuit_break", False),
    Scenario("noisy-alert", "Gateway error alert keeps firing",
             "Error rate on the gateway paged on-call twice in an hour.",
             "gateway", "error_rate", "noisy_client", "customer_id", "cust-0042",
             "rate_limit_customer", True),
    Scenario("config-drift", "Search latency up on some pods",
             "p95 on search drifted up after a config push; the build did not change.",
             "search", "p95", "config_drift", "config_version", BAD_CFG,
             "revert_config", False),
    Scenario("false-alarm", "p95 alert on inventory",
             "p95 on inventory crossed its threshold for a short stretch.",
             "inventory", "p95", "false_alarm", None, None, None, False),
)}


def _customer(rng: random.Random) -> str:
    n = rng.randint(1, 20) if rng.random() < 0.3 else rng.randint(1, CUSTOMERS)
    return f"cust-{n:04d}"


def _base_event(rng: random.Random, ts: int, service: str) -> dict:
    ds = rng.choice(DOWNSTREAMS) if service == "checkout" else "none"
    slow = rng.random() < 0.04
    dur = rng.lognormvariate(4.6, 0.35) * (3 if slow else 1)
    return {
        "ts": ts,
        "service": service,
        "endpoint": rng.choice(ENDPOINTS[service]),
        "status": 500 if rng.random() < 0.008 else 200,
        "duration_ms": round(dur, 1),
        "region": rng.choices(REGIONS, weights=(5, 3, 2))[0],
        "k8s_node": rng.choice(NODES),
        "pod": f"{service}-{rng.randint(1, 12)}",
        "deploy_sha": GOOD_SHA,
        "config_version": GOOD_CFG,
        "customer_id": _customer(rng),
        "downstream": ds,
        "trace_id": f"{rng.getrandbits(48):012x}",
    }


def _fault(rng: random.Random, sc: Scenario, e: dict) -> None:
    s = sc.id
    if s == "bad-deploy" and e["service"] == "checkout":
        if rng.random() < 0.4:
            e["deploy_sha"] = BAD_SHA
            if rng.random() < 0.42:
                e["status"] = 500
                e["duration_ms"] = round(e["duration_ms"] * 1.8, 1)
    elif s == "saturation" and e["k8s_node"] == "node-7" and e["service"] in (
            "checkout", "search"):
        e["duration_ms"] = round(e["duration_ms"] * rng.uniform(5, 9), 1)
        if rng.random() < 0.06:
            e["status"] = 504
    elif s == "dependency" and e["service"] == "checkout":
        if e["downstream"] == "payments-gw":
            e["duration_ms"] = round(rng.uniform(4800, 5200), 1)
            if rng.random() < 0.7:
                e["status"] = 504
    elif s == "noisy-alert" and e["service"] == "gateway":
        if rng.random() < 0.18:
            e["customer_id"] = "cust-0042"
            e["status"] = 401 if rng.random() < 0.9 else 200
            e["duration_ms"] = round(rng.uniform(4, 12), 1)
    elif s == "config-drift" and e["service"] == "search":
        if rng.random() < 0.3:
            e["config_version"] = BAD_CFG
            e["duration_ms"] = round(e["duration_ms"] * rng.uniform(4, 7), 1)
    elif (s == "false-alarm" and e["service"] == "inventory"
          and e["ts"] > WINDOW_END - 90 and rng.random() < 0.5):
        e["duration_ms"] = round(e["duration_ms"] * 2.5, 1)


def generate(scenario_id: str, seed: int = 0) -> list[dict]:
    sc = SCENARIOS[scenario_id]
    rng = random.Random(f"{scenario_id}:{seed}")
    events: list[dict] = []
    for ts in range(0, WINDOW_END, 2):
        for _ in range(rng.choice((1, 1, 2))):
            e = _base_event(rng, ts, rng.choices(SERVICES, weights=(5, 5, 3, 3, 3))[0])
            if ts >= BASE_END:
                _fault(rng, sc, e)
            events.append(e)
    return events
