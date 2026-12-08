"""Deterministic synthetic edge request events, one dict per proxied request.

Each scenario is a 60-minute window: minutes 0-39 are the baseline, 40-59 the
incident window the alert fired on. A fault is injected into exactly one value of
one dimension (the stored ground truth), with confounders left random.
"""

from __future__ import annotations

import random
from dataclasses import dataclass

BASE_END = 2400
WINDOW_END = 3600
SERVICES = ("rest-api", "auth", "storage", "realtime", "functions")
POPS = ("iad-1", "iad-2", "sfo-1", "fra-1", "fra-2", "sin-1", "gru-1", "syd-1")
POP_WEIGHTS = (4, 3, 3, 3, 2, 2, 1, 1)
UPSTREAMS = ("us-pool-1", "us-pool-2", "eu-pool-1", "eu-pool-2", "ap-pool-1", "ap-pool-2")
ENDPOINTS = {
    "rest-api": ("/rest/query", "/rest/rpc", "/rest/insert"),
    "auth": ("/auth/token", "/auth/signup"),
    "storage": ("/storage/get", "/storage/put"),
    "realtime": ("/realtime/ws",),
    "functions": ("/fn/invoke",),
}
GOOD_RULES, BAD_RULES = "rules-v41", "rules-v42"
GOOD_CERT, BAD_CERT = "cert-2026-09", "cert-2025-12"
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
    Scenario("bad-rule-push", "5xx on the REST API after a rule push",
             "Error rate on rest-api tripped its SLO burn alert 10 minutes ago.",
             "rest-api", "error_rate", "bad_rule_push", "rule_version", BAD_RULES,
             "rollback_rules", True),
    Scenario("pop-saturation", "REST API latency climbing",
             "p95 latency on rest-api is over its threshold and still rising.",
             "rest-api", "p95", "pop_saturation", "pop", "sin-1",
             "drain_pop", False),
    Scenario("origin-failure", "Origin timeouts on the REST API",
             "Error rate on rest-api is up; no rules were pushed.",
             "rest-api", "error_rate", "origin_failure", "upstream", "eu-pool-2",
             "failover_origin", False),
    Scenario("noisy-tenant", "Auth error alert keeps firing",
             "Error rate on auth paged on-call twice in an hour.",
             "auth", "error_rate", "noisy_tenant", "customer_id", "cust-0042",
             "rate_limit_customer", True),
    Scenario("cert-expiry", "Handshake errors on the REST API",
             "Error rate on rest-api is up and requests die before they reach an origin.",
             "rest-api", "error_rate", "cert_expiry", "cert_id", BAD_CERT,
             "renew_cert", False),
    Scenario("false-alarm", "p95 alert on the REST API",
             "p95 on rest-api crossed its threshold for a short stretch.",
             "rest-api", "p95", "false_alarm", None, None, None, True),
)}


def _customer(rng: random.Random) -> str:
    n = rng.randint(1, 20) if rng.random() < 0.3 else rng.randint(1, CUSTOMERS)
    return f"cust-{n:04d}"


def _base_event(rng: random.Random, ts: int, service: str) -> dict:
    slow = rng.random() < 0.04
    dur = rng.lognormvariate(4.6, 0.35) * (3 if slow else 1)
    return {
        "ts": ts,
        "service": service,
        "endpoint": rng.choice(ENDPOINTS[service]),
        "status": 500 if rng.random() < 0.008 else 200,
        "duration_ms": round(dur, 1),
        "pop": rng.choices(POPS, weights=POP_WEIGHTS)[0],
        "upstream": rng.choice(UPSTREAMS),
        "rule_version": GOOD_RULES,
        "cert_id": GOOD_CERT,
        "customer_id": _customer(rng),
        "ip_family": rng.choices(("ipv4", "ipv6"), weights=(7, 3))[0],
        "trace_id": f"{rng.getrandbits(48):012x}",
    }


def _fault(rng: random.Random, sc: Scenario, e: dict) -> None:
    s = sc.id
    if s == "bad-rule-push" and e["service"] == "rest-api":
        if rng.random() < 0.4:
            e["rule_version"] = BAD_RULES
            if rng.random() < 0.42:
                e["status"] = 502
                e["duration_ms"] = round(e["duration_ms"] * 1.8, 1)
    elif s == "pop-saturation" and e["pop"] == "sin-1" and e["service"] in (
            "rest-api", "realtime"):
        e["duration_ms"] = round(e["duration_ms"] * rng.uniform(5, 9), 1)
        if rng.random() < 0.06:
            e["status"] = 503
    elif s == "origin-failure" and e["service"] == "rest-api":
        if e["upstream"] == "eu-pool-2":
            e["duration_ms"] = round(rng.uniform(4800, 5200), 1)
            if rng.random() < 0.7:
                e["status"] = 504
    elif s == "noisy-tenant" and e["service"] == "auth":
        if rng.random() < 0.18:
            e["customer_id"] = "cust-0042"
            e["status"] = 429 if rng.random() < 0.9 else 200
            e["duration_ms"] = round(rng.uniform(4, 12), 1)
    elif s == "cert-expiry" and e["service"] == "rest-api":
        if rng.random() < 0.3:
            e["cert_id"] = BAD_CERT
            if rng.random() < 0.7:
                e["status"] = 525
                e["duration_ms"] = round(rng.uniform(20, 60), 1)
    elif (s == "false-alarm" and e["service"] == "rest-api"
          and e["ts"] > WINDOW_END - 60 and rng.random() < 0.5):
        e["duration_ms"] = round(e["duration_ms"] * 2.5, 1)


def generate(scenario_id: str, seed: int = 0) -> list[dict]:
    sc = SCENARIOS[scenario_id]
    rng = random.Random(f"{scenario_id}:{seed}")
    events: list[dict] = []
    for ts in range(0, WINDOW_END, 2):
        for _ in range(rng.choice((1, 1, 2))):
            e = _base_event(rng, ts, rng.choices(SERVICES, weights=(5, 4, 3, 2, 3))[0])
            if ts >= BASE_END:
                _fault(rng, sc, e)
            events.append(e)
    return events
